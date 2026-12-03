"""SMTP 发送重试测试。"""

import pytest

from app.config import settings
from app.services import mailer


@pytest.mark.asyncio
async def test_smtp_retry_succeeds_after_failures(monkeypatch):
    """前两次失败，第三次成功：应完成发送。"""
    calls = {"n": 0}

    async def fake_send(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("smtp temporary failure")

    monkeypatch.setattr(mailer.aiosmtplib, "send", fake_send)
    monkeypatch.setattr(settings, "smtp_host", "smtp.test.local")
    monkeypatch.setattr(settings, "smtp_max_retries", 2)
    monkeypatch.setattr(settings, "smtp_retry_delay", 0)

    sender = mailer.SmtpEmailSender()
    await sender.send("a@b.com", "主题", "文本", "<p>html</p>", "<mid@test>")
    assert calls["n"] == 3


@pytest.mark.asyncio
async def test_smtp_retry_exhausted(monkeypatch):
    """全部重试失败后应抛出异常。"""
    calls = {"n": 0}

    async def always_fail(*args, **kwargs):
        calls["n"] += 1
        raise RuntimeError("smtp down")

    monkeypatch.setattr(mailer.aiosmtplib, "send", always_fail)
    monkeypatch.setattr(settings, "smtp_host", "smtp.test.local")
    monkeypatch.setattr(settings, "smtp_max_retries", 2)
    monkeypatch.setattr(settings, "smtp_retry_delay", 0)

    sender = mailer.SmtpEmailSender()
    with pytest.raises(RuntimeError):
        await sender.send("a@b.com", "主题", "文本", "<p>html</p>", "<mid@test>")
    assert calls["n"] == 3  # 1 次 + 2 次重试


@pytest.mark.asyncio
async def test_smtp_not_configured():
    """未配置 SMTP 时应直接报错，不进入重试。"""
    from app.config import settings as s

    original = s.smtp_host
    s.smtp_host = ""
    try:
        sender = mailer.SmtpEmailSender()
        with pytest.raises(RuntimeError):
            await sender.send("a@b.com", "主题", "文本", "<p>html</p>", "<mid@test>")
    finally:
        s.smtp_host = original
