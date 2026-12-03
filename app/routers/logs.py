"""日志接口与极简管理页面。"""

from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import App, EmailReply, EmailSendLog
from app.security import require_admin

router = APIRouter(tags=["日志"])

_ADMIN_HTML = Path(__file__).resolve().parent.parent.parent / "templates" / "admin.html"
_TEMPLATES_HTML = (
    Path(__file__).resolve().parent.parent.parent / "templates" / "admin_templates.html"
)
_DOCS_HTML = Path(__file__).resolve().parent.parent.parent / "templates" / "admin_docs.html"
_TEST_HTML = Path(__file__).resolve().parent.parent.parent / "templates" / "admin_test.html"


def _to_dict(obj) -> dict:
    """ORM 对象转字典（按表列名取值）。"""
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


@router.get("/api/logs/send", dependencies=[Depends(require_admin)], summary="发送日志")
async def list_send_logs(
    app_id: int | None = Query(default=None, description="按应用过滤"),
    email: str | None = Query(default=None, description="按邮箱过滤"),
    limit: int = Query(default=50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(EmailSendLog)
    if app_id is not None:
        stmt = stmt.where(EmailSendLog.app_id == app_id)
    if email:
        stmt = stmt.where(EmailSendLog.email == email)
    stmt = stmt.order_by(EmailSendLog.sent_at.desc()).limit(limit)
    result = await session.execute(stmt)
    return [_to_dict(r) for r in result.scalars()]


@router.get("/api/logs/reply", dependencies=[Depends(require_admin)], summary="回复日志")
async def list_reply_logs(
    limit: int = Query(default=50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
):
    stmt = (
        select(EmailReply).order_by(EmailReply.received_at.desc()).limit(limit)
    )
    result = await session.execute(stmt)
    return [_to_dict(r) for r in result.scalars()]


@router.get(
    "/api/activity/recent",
    dependencies=[Depends(require_admin)],
    summary="最近动态",
)
async def recent_activity(
    limit: int = Query(default=8, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
):
    """最近发送记录（供首页「最近动态」展示）。"""
    stmt = select(EmailSendLog).order_by(EmailSendLog.sent_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()

    apps = (await session.execute(select(App))).scalars().all()
    name_map = {a.id: a.name for a in apps}

    return [
        {
            "time": r.sent_at,
            "app_id": r.app_id,
            "app_name": name_map.get(r.app_id, f"应用#{r.app_id}"),
            "email": r.email,
            "scene": r.scene,
            "status": r.status,
            "reason": r.fail_reason,
        }
        for r in rows
    ]


@router.get("/admin", response_class=HTMLResponse, include_in_schema=False)
async def admin_page() -> HTMLResponse:
    """极简日志查看页。"""
    return HTMLResponse(_ADMIN_HTML.read_text(encoding="utf-8"))


@router.get("/admin/templates", response_class=HTMLResponse, include_in_schema=False)
async def admin_templates_page() -> HTMLResponse:
    """模板管理页：多应用、模板编辑、实时预览。"""
    return HTMLResponse(_TEMPLATES_HTML.read_text(encoding="utf-8"))


@router.get("/admin/docs", response_class=HTMLResponse, include_in_schema=False)
async def admin_docs_page() -> HTMLResponse:
    """使用文档页：接入方式、模板变量、FAQ。"""
    return HTMLResponse(_DOCS_HTML.read_text(encoding="utf-8"))


@router.get("/admin/test", response_class=HTMLResponse, include_in_schema=False)
async def admin_test_page() -> HTMLResponse:
    """发信测试页：管理员一键发测试邮件。"""
    return HTMLResponse(_TEST_HTML.read_text(encoding="utf-8"))
