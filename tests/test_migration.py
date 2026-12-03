"""轻量迁移测试：旧表缺列时启动应自动补齐。"""

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import _migrate_columns


@pytest.mark.asyncio
async def test_migrate_adds_app_id():
    """模拟旧版 email_send_log（无 app_id），迁移后应补上该列。"""
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
                CREATE TABLE email_send_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email VARCHAR(255),
                    scene VARCHAR(32)
                )
                """
            )
        )

        await conn.run_sync(_migrate_columns)

        cols = await conn.run_sync(
            lambda c: {col["name"] for col in inspect(c).get_columns("email_send_log")}
        )
        assert "app_id" in cols

        # 幂等：再跑一次不应报错
        await conn.run_sync(_migrate_columns)

    await engine.dispose()


@pytest.mark.asyncio
async def test_migrate_skips_missing_table():
    """表不存在时迁移应安全跳过。"""
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(_migrate_columns)  # 不应抛异常
    await engine.dispose()
