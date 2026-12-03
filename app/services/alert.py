"""告警通知：发送失败累计达阈值后推送 webhook，带冷却节流。

webhook 采用钉钉 / 企业微信机器人通用的 text 消息格式：
    {"msgtype": "text", "text": {"content": "..."}}
飞书机器人格式不同，如需对接飞书请自行调整 send_alert 的 payload。
"""

import httpx
from redis.asyncio import Redis

from app.config import settings


async def record_failure(
    redis: Redis, app_id: int, app_name: str, reason: str
) -> bool:
    """记录一次发送失败。

    同一应用 1 小时内失败次数达到阈值、且不在冷却期时推送告警。
    返回是否触发了告警。
    """
    if not settings.alert_webhook_url:
        return False

    # 1. 失败计数（1 小时滑动窗口的简化版：固定 1 小时 TTL）
    fail_key = f"alert:fail:{app_id}"
    count = await redis.incr(fail_key)
    if count == 1:
        await redis.expire(fail_key, 3600)

    if count < settings.alert_fail_threshold:
        return False

    # 2. 冷却检查，避免持续失败时刷屏
    cooldown_key = f"alert:cooldown:{app_id}"
    if await redis.exists(cooldown_key):
        return False
    await redis.set(cooldown_key, "1", ex=settings.alert_cooldown)

    # 3. 触发告警并重置计数
    await redis.delete(fail_key)
    await send_alert(
        title="【验证码邮件系统】发送失败告警",
        content=(
            f"应用：{app_name}（ID {app_id}）\n"
            f"近 1 小时发送失败：{count} 次\n"
            f"最近一次原因：{reason[:200]}"
        ),
    )
    return True


async def send_alert(title: str, content: str) -> bool:
    """推送告警到 webhook。未配置时静默跳过。"""
    if not settings.alert_webhook_url:
        return False
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.post(
                settings.alert_webhook_url,
                json={"msgtype": "text", "text": {"content": f"{title}\n{content}"}},
            )
            resp.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        print(f"[alert] 告警推送失败: {exc}")
        return False
