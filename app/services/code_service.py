"""验证码服务：生成、存储（Redis）、校验。

多应用隔离：Redis key 带 app_id，保证 A 应用发的验证码不能被 B 应用校验。

安全要点：
1. 验证码只存哈希，不存明文，Redis 被拖库也不泄露。
2. 校验成功即删除（一次性使用）。
3. 校验失败超过阈值自动作废，防暴力破解。
"""

import hashlib
import json
import secrets
from typing import Any

from redis.asyncio import Redis

from app.config import settings


def generate_code(length: int = 6) -> str:
    """生成指定位数的数字验证码（密码学安全随机）。"""
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def hash_code(code: str) -> str:
    """对验证码做 SHA256 摘要。"""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


class CodeService:
    """验证码的保存与校验。"""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @staticmethod
    def _key(app_id: int | str, scene: str, email: str) -> str:
        return f"verify:code:{app_id}:{scene}:{email}"

    async def save(self, app_id: int | str, scene: str, email: str, code: str) -> None:
        """保存验证码，TTL 由 settings.code_ttl 决定。"""
        payload = json.dumps({"hash": hash_code(code), "attempts": 0})
        await self._redis.set(
            self._key(app_id, scene, email), payload, ex=settings.code_ttl
        )

    async def verify(
        self, app_id: int | str, scene: str, email: str, code: str
    ) -> tuple[bool, str]:
        """校验验证码。返回 (是否成功, 提示信息)。"""
        key = self._key(app_id, scene, email)
        raw = await self._redis.get(key)
        if raw is None:
            return False, "验证码不存在或已过期，请重新获取"

        data: dict[str, Any] = json.loads(raw)
        if hash_code(code) != data["hash"]:
            attempts = int(data.get("attempts", 0)) + 1
            if attempts >= settings.code_max_attempts:
                await self._redis.delete(key)
                return False, "验证码错误次数过多，已作废，请重新获取"
            data["attempts"] = attempts
            await self._redis.set(key, json.dumps(data), keepttl=True)
            return False, "验证码错误"

        # 校验成功即删除，保证一次性使用
        await self._redis.delete(key)
        return True, "校验成功"
