"""测试公共 fixture：内存数据库 + fakeredis + 假发信器，隔离外部依赖。"""

import os
from types import SimpleNamespace

# 必须在 import app 之前设置，避免读到真实配置/触发外部连接
os.environ["API_KEY"] = "test-key"
os.environ["SMTP_HOST"] = ""
os.environ["IMAP_HOST"] = ""
os.environ["CALLBACK_URL"] = ""

import pytest_asyncio
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import Base, get_session
from app.deps import get_code_service, get_mailer, get_rate_limiter, get_redis
from app.main import app
from app.services import template_service
from app.services.code_service import CodeService
from app.services.rate_limit import RateLimiter


class FakeMailer:
    """假发信器：不发真实邮件，只记录发送调用。"""

    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send(
        self,
        to_email,
        subject,
        text_content,
        html_content,
        message_id,
        from_name=None,
    ) -> None:
        self.sent.append(
            {
                "to": to_email,
                "subject": subject,
                "text_content": text_content,
                "html_content": html_content,
                "message_id": message_id,
                "from_name": from_name,
            }
        )


@pytest_asyncio.fixture(autouse=True)
async def setup_env():
    # 内存数据库（StaticPool 保证多连接共享同一内存库）
    test_engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    test_session = async_sessionmaker(test_engine, expire_on_commit=False)

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 初始化默认应用（api_key 取 .env 的 API_KEY，即 test-key）
    async with test_session() as s:
        await template_service.seed_default_app(s)
        default_app = (await template_service.list_apps(s))[0]

    fake_redis = FakeRedis(decode_responses=True)
    code_service = CodeService(fake_redis)
    rate_limiter = RateLimiter(fake_redis)
    mailer = FakeMailer()

    async def _session():
        async with test_session() as s:
            yield s

    async def _code_service():
        return code_service

    async def _rate_limiter():
        return rate_limiter

    async def _mailer():
        return mailer

    async def _redis():
        return fake_redis

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_code_service] = _code_service
    app.dependency_overrides[get_rate_limiter] = _rate_limiter
    app.dependency_overrides[get_mailer] = _mailer
    app.dependency_overrides[get_redis] = _redis

    yield SimpleNamespace(
        redis=fake_redis,
        code_service=code_service,
        rate_limiter=rate_limiter,
        mailer=mailer,
        default_app=default_app,
        session_factory=test_session,
    )

    app.dependency_overrides.clear()
    await test_engine.dispose()
