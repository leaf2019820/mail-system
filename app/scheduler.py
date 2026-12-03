"""定时任务：周期性地通过 IMAP 拉取用户回复并处理。"""

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from app.config import settings
from app.database import async_session
from app.models import EmailReply, EmailSendLog
from app.services.callback import notify_business
from app.services.receiver import ImapReceiver

logger = logging.getLogger(__name__)


async def poll_replies() -> None:
    """拉取未读邮件 → 去重入库 → 关联验证码邮件 → 回调业务系统。"""
    if not settings.imap_host:
        return

    receiver = ImapReceiver()
    mails = await asyncio.to_thread(receiver.fetch_unread)

    for mail in mails:
        async with async_session() as session:
            # 1. 用 Message-ID 去重，已处理过的跳过
            existing = await session.execute(
                select(EmailReply).where(EmailReply.message_id == mail["message_id"])
            )
            if existing.scalar_one_or_none() is not None:
                continue

            # 2. 通过 In-Reply-To 关联回原始验证码邮件
            matched_send_id = None
            if mail["in_reply_to"]:
                row = await session.execute(
                    select(EmailSendLog.id).where(
                        EmailSendLog.message_id == mail["in_reply_to"]
                    )
                )
                matched_send_id = row.scalar_one_or_none()

            # 3. 入库
            reply = EmailReply(
                message_id=mail["message_id"],
                from_email=mail["from_email"],
                subject=mail["subject"],
                content=mail["content"],
                matched_send_id=matched_send_id,
                status="received",
            )
            session.add(reply)
            await session.commit()

            # 4. 回调业务系统（触发预设动作）
            payload = {**mail, "matched_send_id": matched_send_id}
            ok = await notify_business(payload)
            reply.status = "processed" if ok else "failed"
            await session.commit()

    if mails:
        logger.info("处理回复邮件 %d 封", len(mails))


def start_scheduler() -> AsyncIOScheduler:
    """启动后台调度器（IMAP 收信轮询）。"""
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        poll_replies,
        "interval",
        seconds=settings.imap_poll_interval,
        id="poll_replies",
        replace_existing=True,
    )
    scheduler.start()
    return scheduler
