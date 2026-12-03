"""用量统计接口：按应用聚合发送量、成功/失败数、成功率。"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import App, EmailSendLog
from app.schemas import AppStats, StatsOverview
from app.security import require_admin

router = APIRouter(tags=["统计"], dependencies=[Depends(require_admin)])


def _rate(success: int, total: int) -> float:
    """成功率，保留 4 位小数。"""
    return round(success / total, 4) if total else 0.0


@router.get("/api/stats/overview", response_model=StatsOverview, summary="用量统计")
async def stats_overview(
    days: int = Query(default=7, ge=1, le=90, description="统计最近多少天"),
    session: AsyncSession = Depends(get_session),
) -> StatsOverview:
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    range_start = today_start - timedelta(days=days - 1)

    # 今日总览
    today_stmt = select(
        func.count().label("total"),
        func.sum(case((EmailSendLog.status == "success", 1), else_=0)).label("success"),
        func.sum(case((EmailSendLog.status == "failed", 1), else_=0)).label("failed"),
    ).where(EmailSendLog.sent_at >= today_start)
    today = (await session.execute(today_stmt)).one()

    # 按应用聚合（近 N 天）
    by_app_stmt = (
        select(
            EmailSendLog.app_id,
            func.count().label("total"),
            func.sum(case((EmailSendLog.status == "success", 1), else_=0)).label("success"),
            func.sum(case((EmailSendLog.status == "failed", 1), else_=0)).label("failed"),
        )
        .where(EmailSendLog.sent_at >= range_start)
        .group_by(EmailSendLog.app_id)
    )
    by_app_rows = (await session.execute(by_app_stmt)).all()

    # 应用名映射
    apps = (await session.execute(select(App))).scalars().all()
    name_map = {a.id: a.name for a in apps}

    by_app: list[AppStats] = []
    range_total = 0
    for row in by_app_rows:
        total = int(row.total or 0)
        success = int(row.success or 0)
        failed = int(row.failed or 0)
        range_total += total
        by_app.append(
            AppStats(
                app_id=row.app_id,
                app_name=name_map.get(row.app_id, f"应用#{row.app_id}"),
                total=total,
                success=success,
                failed=failed,
                success_rate=_rate(success, total),
            )
        )
    by_app.sort(key=lambda x: x.total, reverse=True)

    today_total = int(today.total or 0)
    today_success = int(today.success or 0)
    today_failed = int(today.failed or 0)

    return StatsOverview(
        days=days,
        today_total=today_total,
        today_success=today_success,
        today_failed=today_failed,
        today_success_rate=_rate(today_success, today_total),
        range_total=range_total,
        by_app=by_app,
    )
