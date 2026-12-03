"""邮件发送：SMTP 异步实现（带失败重试）+ Message-ID 生成。

模板渲染已移至 template_service，这里只负责组装邮件并发送。
"""

import asyncio
from abc import ABC, abstractmethod
from email.message import EmailMessage
from email.utils import make_msgid
from uuid import uuid4

import aiosmtplib

from app.config import settings


def make_message_id(scene: str) -> str:
    """生成带自定义前缀的 Message-ID，便于收信时通过 In-Reply-To 关联。"""
    domain = settings.mail_from.split("@")[-1] if settings.mail_from else "localhost"
    return make_msgid(domain=domain, idstring=f"verify-{scene}-{uuid4().hex}")


class EmailSender(ABC):
    """发送器抽象，测试时用 FakeSender 替换。"""

    @abstractmethod
    async def send(
        self,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
        message_id: str,
        from_name: str | None = None,
    ) -> None:
        """发送一封邮件，失败时抛出异常。"""


class SmtpEmailSender(EmailSender):
    """基于 aiosmtplib 的异步 SMTP 发送器，失败自动重试。"""

    async def send(
        self,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
        message_id: str,
        from_name: str | None = None,
    ) -> None:
        if not settings.smtp_host:
            raise RuntimeError("SMTP 未配置，请在 .env 中填写 SMTP_HOST 等发信参数")

        display_name = from_name or settings.mail_from_name
        message = EmailMessage()
        message["From"] = f"{display_name} <{settings.mail_from}>"
        message["To"] = to_email
        message["Subject"] = subject
        message["Message-ID"] = message_id
        if settings.mail_reply_to:
            message["Reply-To"] = settings.mail_reply_to

        message.set_content(text_content)
        message.add_alternative(html_content, subtype="html")

        # 失败重试：最后一次仍失败才抛出
        attempts = max(0, settings.smtp_max_retries) + 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                await aiosmtplib.send(
                    message,
                    hostname=settings.smtp_host,
                    port=settings.smtp_port,
                    username=settings.smtp_username,
                    password=settings.smtp_password,
                    use_tls=settings.smtp_use_ssl,
                )
                return
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < attempts - 1:
                    # 间隔递增：1x, 2x, ...
                    await asyncio.sleep(settings.smtp_retry_delay * (attempt + 1))

        assert last_exc is not None
        raise last_exc
