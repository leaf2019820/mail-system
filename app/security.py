"""API 鉴权。

三种场景：
- require_app：按 X-API-Key 识别接入应用（发信/校验接口用）
- require_admin：管理接口，支持「X-Admin-Key 直接密钥」或「Bearer 会话 token」
- extract_bearer：从 Authorization 头提取 token（登出时用）
"""

import secrets

from fastapi import Depends, Header, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.deps import get_redis
from app.models import App
from app.services import session_service, template_service


def extract_bearer(authorization: str) -> str:
    """从 Authorization: Bearer xxx 中取出 token。"""
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return ""


async def require_app(
    x_api_key: str = Header(default=""),
    session: AsyncSession = Depends(get_session),
) -> App:
    """校验请求头 X-API-Key，返回对应的接入应用。"""
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少 X-API-Key 请求头",
        )
    app = await template_service.get_app_by_api_key(session, x_api_key)
    if app is None or app.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的 API Key 或应用已被禁用",
        )
    return app


async def require_admin(
    x_admin_key: str = Header(default=""),
    authorization: str = Header(default=""),
    redis: Redis = Depends(get_redis),
) -> None:
    """管理鉴权，支持两种方式：

    1. `X-Admin-Key: <管理员密钥>` —— 适合 curl / 程序调用
    2. `Authorization: Bearer <token>` —— 浏览器登录后的会话
    """
    expected = settings.admin_key or settings.api_key

    # 方式一：直接密钥（常数时间比较，防时序攻击）
    if x_admin_key and secrets.compare_digest(x_admin_key, expected):
        return

    # 方式二：会话 token
    token = extract_bearer(authorization)
    if token and await session_service.validate_session(redis, token):
        return

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="未登录或会话已过期，请重新登录",
    )
