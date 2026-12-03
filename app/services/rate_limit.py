"""限流防刷：防止 SMTP 账号被滥用为垃圾邮件轰炸源。

多应用隔离：限流维度为「应用 + 邮箱」「应用 + IP」，不同应用互不影响。

四层策略：
1. IP 维度每小时 / 每日上限（粗粒度，防换邮箱刷）
2. 同一应用下同一邮箱两次发送之间至少间隔 N 秒
3. 同邮箱每小时上限
4. 同邮箱每日上限
"""

from redis.asyncio import Redis

from app.config import settings


class RateLimitError(Exception):
    """限流拒绝，message 为对外的提示文案。"""


class RateLimiter:
    """基于 Redis 的验证码发送限流器。"""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def check_and_mark(
        self, app_id: int | str, email: str, ip: str = ""
    ) -> None:
        """检查是否允许发送，允许则立即占用一次额度。

        任一层不满足时抛出 RateLimitError。
        """
        prefix = f"verify:limit:{app_id}"

        # ---------- 1. IP 维度（粗粒度防线，优先拦截换邮箱刷） ----------
        if ip:
            ip_hourly_key = f"{prefix}:ip:{ip}:hourly"
            ip_hourly = await self._redis.incr(ip_hourly_key)
            if ip_hourly == 1:
                await self._redis.expire(ip_hourly_key, 3600)
            if ip_hourly > settings.code_ip_hourly_limit:
                raise RateLimitError("当前网络请求过于频繁，请稍后再试")

            ip_daily_key = f"{prefix}:ip:{ip}:daily"
            ip_daily = await self._redis.incr(ip_daily_key)
            if ip_daily == 1:
                await self._redis.expire(ip_daily_key, 86400)
            if ip_daily > settings.code_ip_daily_limit:
                raise RateLimitError("当前网络今日请求次数已达上限，请明天再试")

        # ---------- 2. 邮箱重发间隔 ----------
        interval_key = f"{prefix}:interval:{email}"
        if await self._redis.exists(interval_key):
            raise RateLimitError(
                f"发送太频繁，请 {settings.code_resend_interval} 秒后再试"
            )

        # ---------- 3. 邮箱每小时上限 ----------
        hourly_key = f"{prefix}:hourly:{email}"
        hourly = await self._redis.incr(hourly_key)
        if hourly == 1:
            await self._redis.expire(hourly_key, 3600)
        if hourly > settings.code_hourly_limit:
            raise RateLimitError("该邮箱每小时的发送次数已达上限，请稍后再试")

        # ---------- 4. 邮箱每日上限 ----------
        daily_key = f"{prefix}:daily:{email}"
        daily = await self._redis.incr(daily_key)
        if daily == 1:
            await self._redis.expire(daily_key, 86400)
        if daily > settings.code_daily_limit:
            raise RateLimitError("该邮箱今日的发送次数已达上限，请明天再试")

        # ---------- 5. 全部通过，占用一次发送间隔 ----------
        await self._redis.set(interval_key, "1", ex=settings.code_resend_interval)
