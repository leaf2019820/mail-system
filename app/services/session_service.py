"""管理后台会话：基于 Redis 的登录态。

设计：
- 登录成功后生成随机 token，存 Redis，TTL 默认 2 天
- 每次请求滑动续期（有操作就延长，长期不用自然过期）
- 登出立即删除，可主动失效
"""

import secrets

from redis.asyncio import Redis

from app.config import settings

_PREFIX = "session:admin:"


async def create_session(redis: Redis) -> tuple[str, int]:
    """创建会话，返回 (token, 有效期秒数)。"""
    token = secrets.token_urlsafe(32)
    ttl = settings.session_ttl
    await redis.set(f"{_PREFIX}{token}", "1", ex=ttl)
    return token, ttl


async def validate_session(redis: Redis, token: str) -> bool:
    """校验会话并滑动续期。"""
    if not token:
        return False
    key = f"{_PREFIX}{token}"
    if not await redis.exists(key):
        return False
    await redis.expire(key, settings.session_ttl)
    return True


async def delete_session(redis: Redis, token: str) -> None:
    """删除会话（登出）。"""
    if token:
        await redis.delete(f"{_PREFIX}{token}")
