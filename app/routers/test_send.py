"""发信测试：管理员在后台直接发一封测试邮件，验证配置是否正常。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.deps import get_code_service, get_mailer
from app.models import EmailSendLog
from app.schemas import TestSendRequest, TestSendResponse
from app.security import require_admin
from app.services import template_service
from app.services.code_service import CodeService, generate_code, hash_code
from app.services.mailer import EmailSender, make_message_id

router = APIRouter(tags=["测试"], dependencies=[Depends(require_admin)])


@router.post("/api/test/send", response_model=TestSendResponse, summary="发送测试邮件")
async def test_send(
    req: TestSendRequest,
    session: AsyncSession = Depends(get_session),
    code_service: CodeService = Depends(get_code_service),
    mailer: EmailSender = Depends(get_mailer),
) -> TestSendResponse:
    app = await template_service.get_app_by_id(session, req.app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="应用不存在")

    # 注意：必须取 .value，枚举直接转字符串会变成 VerifyScene.login
    scene = req.scene.value

    tpl = await template_service.get_template(session, app.id, scene)
    if tpl is None:
        raise HTTPException(
            status_code=400, detail=f"应用未配置 {scene} 场景的模板"
        )

    code = generate_code()
    ttl_minutes = max(1, settings.code_ttl // 60)
    subject, text, html = template_service.render_template(
        tpl, app.name, code, ttl_minutes
    )
    message_id = make_message_id(scene)

    try:
        await mailer.send(
            req.email, subject, text, html, message_id, from_name=app.name
        )
    except Exception as exc:  # noqa: BLE001
        session.add(
            EmailSendLog(
                app_id=app.id,
                email=req.email,
                scene=scene,
                code_hash="",
                message_id=message_id,
                ip="admin-test",
                status="failed",
                fail_reason=str(exc)[:250],
            )
        )
        await session.commit()
        raise HTTPException(status_code=502, detail=f"发送失败：{exc}") from exc

    # 测试邮件同样写入验证码，方便用 check 接口验证整条链路
    await code_service.save(app.id, scene, req.email, code)

    session.add(
        EmailSendLog(
            app_id=app.id,
            email=req.email,
            scene=scene,
            code_hash=hash_code(code),
            message_id=message_id,
            ip="admin-test",
            status="success",
            fail_reason="",
        )
    )
    await session.commit()

    return TestSendResponse(ok=True, message="测试邮件已发送，请查收（含垃圾箱）")
