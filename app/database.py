"""数据库连接：异步 SQLAlchemy。

本地开发默认 SQLite，生产服务器通过 DATABASE_URL 切换为 MySQL。
"""

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.app_debug,
    future=True,
)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


async def get_session() -> AsyncSession:
    """FastAPI 依赖：提供一个数据库会话。"""
    async with async_session() as session:
        yield session


# 轻量迁移清单：(表名, 列名, 列定义)
# create_all 只建新表，不会给已有表加列，这里在启动时补齐。
_COLUMN_MIGRATIONS = [
    ("email_send_log", "app_id", "BIGINT NOT NULL DEFAULT 0"),
]


def _migrate_columns(sync_conn) -> None:
    """为已存在的表补充新增列（幂等，可反复执行）。"""
    inspector = inspect(sync_conn)
    tables = set(inspector.get_table_names())
    for table, column, ddl in _COLUMN_MIGRATIONS:
        if table not in tables:
            continue
        columns = {c["name"] for c in inspector.get_columns(table)}
        if column not in columns:
            sync_conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


async def init_db() -> None:
    """建表 + 补列（幂等，可反复调用）。"""
    from app import models  # noqa: F401  确保模型已注册

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_columns)
