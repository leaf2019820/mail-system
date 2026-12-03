"""验证码接口：发送验证码、校验验证码。

多应用：通过 X-API-Key 识别应用，模板、验证码、限流均按应用隔离。
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.deps import get_code_service, get_mailer, get_rate_limiter, get_redis
from app.models import App, EmailSendLog
from app.schemas import (
    CheckCodeRequest,
    CheckCodeResponse,
    SendCodeRequest,
    SendCodeResponse,
)
from app.security import require_app
from app.services import alert as alert_service
from app.services import template_service
from app.services.code_service import CodeService, generate_code, hash_code
from app.services.mailer import EmailSender, make_message_id
from app.services.rate_limit import RateLimitError, RateLimiter

router = APIRouter(prefix="/api/verify", tags=["验证码"])


def _client_ip(request: Request) -> str:
    """优先取反向代理透传的真实 IP。"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


@router.post("/send", response_model=SendCodeResponse, summary="发送验证码")
async def send_code(
    req: SendCodeRequest,
    request: Request,
    app: App = Depends(require_app),
    session: AsyncSession = Depends(get_session),
    code_service: CodeService = Depends(get_code_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
    mailer: EmailSender = Depends(get_mailer),
    redis=Depends(get_redis),
) -> SendCodeResponse:
    email = req.email
    scene = req.scene.value
    ip = _client_ip(request)

    # 1. 限流防刷（邮箱 + IP 双维度，按应用隔离）
    try:
        await limiter.check_and_mark(app.id, email, ip)
    except RateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))

    # 2. 取该应用该场景的模板
    tpl = await template_service.get_template(session, app.id, scene)
    if tpl is None:
        raise HTTPException(
            status_code=500,
            detail=f"应用未配置 {scene} 场景的邮件模板，请联系管理员",
        )

    # 3. 生成验证码并渲染模板
    code = generate_code()
    ttl_minutes = max(1, settings.code_ttl // 60)
    subject, text, html = template_service.render_template(
        tpl, app.name, code, ttl_minutes
    )
    message_id = make_message_id(scene)

    # 4. 发送（失败则记录失败日志，不写入验证码）
    try:
        await mailer.send(email, subject, text, html, message_id, from_name=app.name)
    except Exception as exc:  # noqa: BLE001
        session.add(
            EmailSendLog(
                app_id=app.id,
                email=email,
                scene=scene,
                code_hash="",
                message_id=message_id,
                ip=ip,
                status="failed",
                fail_reason=str(exc)[:250],
            )
        )
        await session.commit()
        # 失败累计达阈值时推送告警（未配置 webhook 则静默跳过）
        await alert_service.record_failure(redis, app.id, app.name, str(exc))
        raise HTTPException(status_code=502, detail="邮件发送失败，请稍后再试") from exc

    # 5. 发送成功后才写入验证码（按应用隔离）
    await code_service.save(app.id, scene, email, code)

    # 6. 记录发送日志（只存哈希，绝不存明文）
    session.add(
        EmailSendLog(
            app_id=app.id,
            email=email,
            scene=scene,
            code_hash=hash_code(code),
            message_id=message_id,
            ip=ip,
            status="success",
            fail_reason="",
        )
    )
    await session.commit()

    return SendCodeResponse(ok=True, message="验证码已发送，请查收邮件")


@router.post("/check", response_model=CheckCodeResponse, summary="校验验证码")
async def check_code(
    req: CheckCodeRequest,
    app: App = Depends(require_app),
    code_service: CodeService = Depends(get_code_service),
) -> CheckCodeResponse:
    ok, message = await code_service.verify(
        app.id, req.scene.value, req.email, req.code
    )
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return CheckCodeResponse(ok=True, message="验证码校验成功")
