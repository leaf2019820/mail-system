"""管理后台认证：登录 / 登出 / 登录状态查询。"""

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from redis.asyncio import Redis

from app.config import settings
from app.deps import get_redis
from app.schemas import LoginRequest, LoginResponse
from app.security import extract_bearer
from app.services import session_service

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/login", response_model=LoginResponse, summary="管理员登录")
async def login(
    req: LoginRequest,
    redis: Redis = Depends(get_redis),
) -> LoginResponse:
    expected = settings.admin_key or settings.api_key
    if not secrets.compare_digest(req.admin_key, expected):
        raise HTTPException(status_code=401, detail="管理密钥错误")

    token, ttl = await session_service.create_session(redis)
    return LoginResponse(token=token, expires_in=ttl)


@router.post("/logout", summary="退出登录")
async def logout(
    authorization: str = Header(default=""),
    redis: Redis = Depends(get_redis),
) -> dict:
    await session_service.delete_session(redis, extract_bearer(authorization))
    return {"ok": True}


@router.get("/me", summary="当前登录状态")
async def me(
    authorization: str = Header(default=""),
    redis: Redis = Depends(get_redis),
) -> dict:
    token = extract_bearer(authorization)
    if not await session_service.validate_session(redis, token):
        raise HTTPException(status_code=401, detail="未登录或会话已过期")
    return {"authenticated": True}
