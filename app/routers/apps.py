"""应用与模板管理接口（需 X-Admin-Key）。

提供：
- 内置预设列表
- 应用创建 / 列表
- 模板查询 / 更新 / 预览
- 一键套用预设
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.builtin_templates import BUILTIN_TEMPLATES, SCENE_NAMES, preset_names
from app.database import get_session
from app.models import App
from app.schemas import (
    AppCreateRequest,
    AppResponse,
    AppStatusRequest,
    AppUpdateRequest,
    TemplatePreviewRequest,
    TemplatePreviewResponse,
    TemplateResponse,
    TemplateUpdateRequest,
)
from app.security import require_admin
from app.services import template_service

router = APIRouter(
    prefix="/api/apps",
    tags=["应用管理"],
    dependencies=[Depends(require_admin)],
)


@router.get("/presets", summary="内置模板预设列表")
async def list_presets() -> list[dict[str, str]]:
    return preset_names()


@router.post("", response_model=AppResponse, summary="创建应用")
async def create_app(
    req: AppCreateRequest,
    session: AsyncSession = Depends(get_session),
) -> App:
    # 校验预设
    if req.preset not in BUILTIN_TEMPLATES:
        raise HTTPException(
            status_code=400,
            detail=f"无效的预设，可选：{list(BUILTIN_TEMPLATES)}",
        )
    # 校验 app_key 唯一
    existing = await session.execute(select(App).where(App.app_key == req.app_key))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=400, detail=f"应用标识 {req.app_key} 已存在")

    return await template_service.create_app(
        session, req.name, req.app_key, req.preset
    )


@router.get("", response_model=list[AppResponse], summary="应用列表")
async def list_apps(session: AsyncSession = Depends(get_session)) -> list[App]:
    return await template_service.list_apps(session)


@router.patch("/{app_id}", response_model=AppResponse, summary="修改应用名称")
async def update_app(
    app_id: int,
    req: AppUpdateRequest,
    session: AsyncSession = Depends(get_session),
) -> App:
    app = await template_service.update_app_name(session, app_id, req.name)
    if app is None:
        raise HTTPException(status_code=404, detail="应用不存在")
    return app


@router.patch("/{app_id}/status", response_model=AppResponse, summary="启用/禁用应用")
async def update_app_status(
    app_id: int,
    req: AppStatusRequest,
    session: AsyncSession = Depends(get_session),
) -> App:
    app = await template_service.update_app_status(session, app_id, req.status)
    if app is None:
        raise HTTPException(status_code=404, detail="应用不存在")
    return app


@router.delete("/{app_id}", summary="删除应用")
async def delete_app(
    app_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = await template_service.delete_app(session, app_id)
    if result == "not_found":
        raise HTTPException(status_code=404, detail="应用不存在")
    if result == "default_protected":
        raise HTTPException(status_code=400, detail="默认应用不能删除")
    return {"ok": True, "message": "应用已删除"}


@router.get(
    "/{app_id}/templates",
    response_model=list[TemplateResponse],
    summary="应用模板列表",
)
async def list_templates(
    app_id: int,
    session: AsyncSession = Depends(get_session),
):
    app = await template_service.get_app_by_id(session, app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="应用不存在")
    return await template_service.list_templates(session, app_id)


@router.put(
    "/{app_id}/templates/{scene}",
    response_model=TemplateResponse,
    summary="更新模板",
)
async def update_template(
    app_id: int,
    scene: str,
    req: TemplateUpdateRequest,
    session: AsyncSession = Depends(get_session),
):
    if scene not in SCENE_NAMES:
        raise HTTPException(
            status_code=400,
            detail=f"无效场景，可选：{list(SCENE_NAMES.keys())}",
        )
    app = await template_service.get_app_by_id(session, app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="应用不存在")

    return await template_service.update_template(
        session,
        app_id,
        scene,
        subject=req.subject,
        html=req.html,
        text_content=req.text_content,
    )


@router.post(
    "/{app_id}/templates/{scene}/preview",
    response_model=TemplatePreviewResponse,
    summary="预览模板（不落库）",
)
async def preview_template(
    app_id: int,
    scene: str,
    req: TemplatePreviewRequest,
) -> TemplatePreviewResponse:
    if scene not in SCENE_NAMES:
        raise HTTPException(
            status_code=400,
            detail=f"无效场景，可选：{list(SCENE_NAMES.keys())}",
        )
    result = template_service.render_preview(
        subject=req.subject,
        html=req.html,
        text_content=req.text_content,
        company=req.company,
        scene=scene,
        code=req.code,
        ttl_minutes=req.ttl_minutes,
    )
    return TemplatePreviewResponse(**result)


@router.post("/{app_id}/apply-preset/{preset}", summary="一键套用内置预设")
async def apply_preset(
    app_id: int,
    preset: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    if preset not in BUILTIN_TEMPLATES:
        raise HTTPException(
            status_code=400,
            detail=f"无效的预设，可选：{list(BUILTIN_TEMPLATES)}",
        )
    app = await template_service.get_app_by_id(session, app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="应用不存在")

    await template_service.apply_preset(session, app_id, preset)
    return {"ok": True, "message": f"已套用预设「{BUILTIN_TEMPLATES[preset]['name']}」"}
