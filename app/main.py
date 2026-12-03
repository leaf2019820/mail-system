"""FastAPI 应用入口。"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import async_session, init_db
from app.routers import apps, auth, logs, stats, test_send, verify
from app.scheduler import start_scheduler
from app.services import template_service

_BASE_DIR = Path(__file__).resolve().parent.parent
_HOME_HTML = _BASE_DIR / "templates" / "home.html"
_STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：建表 → 初始化默认应用（向后兼容）→ 启动收信调度器
    await init_db()
    async with async_session() as session:
        await template_service.seed_default_app(session)
    scheduler = start_scheduler()
    yield
    # 关闭时：停止调度器
    scheduler.shutdown(wait=False)


app = FastAPI(
    title="验证码邮件系统",
    description="多应用验证码邮件发送与接收服务",
    version="2.1.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

app.include_router(verify.router)
app.include_router(auth.router)
app.include_router(apps.router)
app.include_router(stats.router)
app.include_router(test_send.router)
app.include_router(logs.router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root() -> HTMLResponse:
    """控制台首页（未登录显示登录框）。"""
    return HTMLResponse(_HOME_HTML.read_text(encoding="utf-8"))


@app.get("/health", tags=["系统"])
async def health() -> dict:
    return {"status": "ok", "debug": settings.app_debug}
