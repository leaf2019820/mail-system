"""应用与模板服务层。

职责：
- 应用：按 api_key 识别、创建、列出
- 模板：按 (app_id, scene) 查找、更新、渲染
- 初始化：首次启动时为 .env 的 API_KEY 创建默认应用，保证向后兼容
"""

import secrets

from jinja2 import Environment
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.builtin_templates import (
    ALL_SCENES,
    BUILTIN_TEMPLATES,
    DEFAULT_PRESET,
    SCENE_NAMES,
)
from app.config import settings
from app.models import App, EmailTemplate

# autoescape=True：模板正文可信，但变量（验证码等）会被转义，防止注入
_jinja = Environment(autoescape=True)


# ==================== 应用 ====================

async def get_app_by_api_key(session: AsyncSession, api_key: str) -> App | None:
    """按 api_key 查找应用。"""
    if not api_key:
        return None
    result = await session.execute(select(App).where(App.api_key == api_key))
    return result.scalar_one_or_none()


async def get_app_by_id(session: AsyncSession, app_id: int) -> App | None:
    result = await session.execute(select(App).where(App.id == app_id))
    return result.scalar_one_or_none()


async def list_apps(session: AsyncSession) -> list[App]:
    result = await session.execute(select(App).order_by(App.id))
    return list(result.scalars())


def generate_api_key() -> str:
    """生成应用发信密钥。"""
    return f"ak_{secrets.token_urlsafe(32)}"


async def create_app(
    session: AsyncSession,
    name: str,
    app_key: str,
    preset: str = DEFAULT_PRESET,
) -> App:
    """创建应用，并从预设复制 4 个场景的模板。"""
    app = App(
        name=name,
        app_key=app_key,
        api_key=generate_api_key(),
        status="active",
    )
    session.add(app)
    await session.flush()  # 取得自增 id
    await _fill_templates_from_preset(session, app.id, preset)
    await session.commit()
    await session.refresh(app)
    return app


async def update_app_name(session: AsyncSession, app_id: int, name: str) -> App | None:
    """修改应用名称（邮件里显示的品牌名）。"""
    app = await get_app_by_id(session, app_id)
    if app is None:
        return None
    app.name = name
    await session.commit()
    await session.refresh(app)
    return app


async def update_app_status(
    session: AsyncSession, app_id: int, status: str
) -> App | None:
    """启用 / 禁用应用。禁用后该应用的 API Key 立即失效。"""
    app = await get_app_by_id(session, app_id)
    if app is None:
        return None
    app.status = status
    await session.commit()
    await session.refresh(app)
    return app


async def delete_app(session: AsyncSession, app_id: int) -> str:
    """删除应用及其模板。

    返回：
    - "not_found"：应用不存在
    - "default_protected"：默认应用不可删除
    - "deleted"：删除成功

    发送日志保留（历史记录不随应用删除而丢失）。
    """
    app = await get_app_by_id(session, app_id)
    if app is None:
        return "not_found"
    if app.app_key == "default":
        return "default_protected"

    await session.execute(delete(EmailTemplate).where(EmailTemplate.app_id == app_id))
    await session.delete(app)
    await session.commit()
    return "deleted"


async def _fill_templates_from_preset(session: AsyncSession, app_id: int, preset: str) -> None:
    """把某套预设写入该应用的 4 个场景。"""
    preset_data = BUILTIN_TEMPLATES.get(preset, BUILTIN_TEMPLATES[DEFAULT_PRESET])
    for scene in ALL_SCENES:
        session.add(
            EmailTemplate(
                app_id=app_id,
                scene=scene,
                subject=preset_data["subject"],
                html=preset_data["html"],
                text_content=preset_data["text"],
            )
        )


# ==================== 模板 ====================

async def get_template(session: AsyncSession, app_id: int, scene: str) -> EmailTemplate | None:
    result = await session.execute(
        select(EmailTemplate).where(
            EmailTemplate.app_id == app_id,
            EmailTemplate.scene == scene,
        )
    )
    return result.scalar_one_or_none()


async def list_templates(session: AsyncSession, app_id: int) -> list[EmailTemplate]:
    result = await session.execute(
        select(EmailTemplate)
        .where(EmailTemplate.app_id == app_id)
        .order_by(EmailTemplate.scene)
    )
    return list(result.scalars())


async def update_template(
    session: AsyncSession,
    app_id: int,
    scene: str,
    subject: str,
    html: str,
    text_content: str,
) -> EmailTemplate:
    """更新（或新建）某个应用某个场景的模板。"""
    tpl = await get_template(session, app_id, scene)
    if tpl is None:
        tpl = EmailTemplate(
            app_id=app_id,
            scene=scene,
            subject=subject,
            html=html,
            text_content=text_content,
        )
        session.add(tpl)
    else:
        tpl.subject = subject
        tpl.html = html
        tpl.text_content = text_content
    await session.commit()
    await session.refresh(tpl)
    return tpl


async def apply_preset(session: AsyncSession, app_id: int, preset: str) -> None:
    """把某个预设整体套用到应用（覆盖 4 个场景的模板）。"""
    preset_data = BUILTIN_TEMPLATES.get(preset, BUILTIN_TEMPLATES[DEFAULT_PRESET])
    for scene in ALL_SCENES:
        await update_template(
            session,
            app_id,
            scene,
            subject=preset_data["subject"],
            html=preset_data["html"],
            text_content=preset_data["text"],
        )


def render_template(
    tpl: EmailTemplate,
    company: str,
    code: str,
    ttl_minutes: int,
) -> tuple[str, str, str]:
    """渲染模板，返回 (subject, text_content, html_content)。"""
    context = {
        "company": company,
        "scene_name": SCENE_NAMES.get(tpl.scene, tpl.scene),
        "code": code,
        "ttl_minutes": ttl_minutes,
    }
    subject = _jinja.from_string(tpl.subject).render(**context)
    text_content = _jinja.from_string(tpl.text_content).render(**context)
    html_content = _jinja.from_string(tpl.html).render(**context)
    return subject, text_content, html_content


def render_preview(
    subject: str,
    html: str,
    text_content: str,
    company: str,
    scene: str,
    code: str = "123456",
    ttl_minutes: int = 10,
) -> dict[str, str]:
    """渲染预览（不落库），供管理页面实时预览。"""
    context = {
        "company": company,
        "scene_name": SCENE_NAMES.get(scene, scene),
        "code": code,
        "ttl_minutes": ttl_minutes,
    }
    return {
        "subject": _jinja.from_string(subject).render(**context),
        "html": _jinja.from_string(html).render(**context),
        "text": _jinja.from_string(text_content).render(**context),
    }


# ==================== 初始化 ====================

async def seed_default_app(session: AsyncSession) -> None:
    """首次启动：用 .env 的 API_KEY 创建默认应用，保持老调用方零改动。"""
    result = await session.execute(select(App).limit(1))
    if result.scalar_one_or_none() is not None:
        return

    app = App(
        name=settings.mail_from_name or "默认应用",
        app_key="default",
        api_key=settings.api_key,
        status="active",
    )
    session.add(app)
    await session.flush()
    await _fill_templates_from_preset(session, app.id, DEFAULT_PRESET)
    await session.commit()
