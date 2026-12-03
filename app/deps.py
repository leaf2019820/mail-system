"""依赖注入：全局单例（Redis 客户端、各服务）。"""

from redis.asyncio import Redis

from app.config import settings
from app.services.code_service import CodeService
from app.services.mailer import EmailSender, SmtpEmailSender
from app.services.rate_limit import RateLimiter

# Redis 客户端（惰性连接，未启动 Redis 也不影响服务启动）
redis_client = Redis.from_url(settings.redis_url, decode_responses=True)

# 服务单例
code_service = CodeService(redis_client)
rate_limiter = RateLimiter(redis_client)
mailer: EmailSender = SmtpEmailSender()


async def get_redis() -> Redis:
    """返回 Redis 客户端（测试时可通过 dependency_overrides 替换）。"""
    return redis_client


async def get_code_service() -> CodeService:
    return code_service


async def get_rate_limiter() -> RateLimiter:
    return rate_limiter


async def get_mailer() -> EmailSender:
    return mailer
