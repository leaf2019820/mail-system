"""回调业务系统：把解析到的用户回复推送给你的业务服务。"""

import httpx

from app.config import settings


async def notify_business(payload: dict) -> bool:
    """将解析结果以 JSON POST 回调给业务系统。

    返回是否回调成功；未配置 CALLBACK_URL 时直接视为成功（跳过）。
    """
    if not settings.callback_url:
        return True

    headers = {"Content-Type": "application/json"}
    if settings.callback_token:
        headers["Authorization"] = f"Bearer {settings.callback_token}"

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(settings.callback_url, json=payload, headers=headers)
            resp.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        print(f"[callback] 回调失败: {exc}")
        return False
