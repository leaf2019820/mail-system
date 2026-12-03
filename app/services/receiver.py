"""邮件接收：IMAP 拉取未读邮件并解析。

imaplib 是同步库，在异步上下文里通过 asyncio.to_thread 调用，避免阻塞事件循环。
"""

import email as email_lib
import imaplib
import re
from email.header import decode_header, make_header
from email.utils import parseaddr
from typing import Any

from app.config import settings

_MSGID_RE = re.compile(r"<([^>]+)>")


def _decode(value: str | None) -> str:
    """解码邮件头中的中文（处理 =?utf-8?...?= 编码）。"""
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _decode_payload(part: Any) -> str:
    """按字符集解码邮件正文，失败时容忍替换。"""
    charset = part.get_content_charset() or "utf-8"
    payload = part.get_payload(decode=True)
    if payload is None:
        return ""
    return payload.decode(charset, errors="replace")


def _extract_body(msg: Any) -> str:
    """优先取 text/plain，其次 text/html，递归遍历 multipart。"""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return _decode_payload(part)
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                return _decode_payload(part)
        return ""
    return _decode_payload(msg)


def _extract_referenced_id(header_value: str | None) -> str:
    """从 In-Reply-To / References 中提取被回复邮件的 Message-ID。"""
    if not header_value:
        return ""
    match = _MSGID_RE.search(header_value)
    return match.group(1) if match else header_value.strip()


class ImapReceiver:
    """通过 IMAP 协议拉取收件箱中的未读邮件。"""

    def fetch_unread(self) -> list[dict[str, str]]:
        """同步拉取所有未读邮件，返回解析后的字典列表。

        未配置 IMAP 时返回空列表（不抛异常，便于本地开发无收信环境时运行）。
        """
        if not settings.imap_host:
            return []

        results: list[dict[str, str]] = []
        try:
            with imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port) as conn:
                conn.login(settings.imap_username, settings.imap_password)
                conn.select("INBOX")
                status, data = conn.search(None, "UNSEEN")
                if status != "OK" or not data or not data[0]:
                    return results
                for num in data[0].split():
                    typ, msg_data = conn.fetch(num, "(RFC822)")
                    if typ != "OK" or not msg_data or not msg_data[0]:
                        continue
                    msg = email_lib.message_from_bytes(msg_data[0][1])
                    results.append(self._parse(msg))
        except imaplib.IMAP4.error as exc:
            # 记录但不中断：单次拉取失败，下个周期重试
            print(f"[receiver] IMAP 拉取失败: {exc}")
            return []
        return results

    @staticmethod
    def _parse(msg: Any) -> dict[str, str]:
        return {
            "message_id": msg["Message-ID"] or "",
            "in_reply_to": _extract_referenced_id(msg["In-Reply-To"] or msg["References"]),
            "from_email": parseaddr(msg["From"])[1],
            "subject": _decode(msg["Subject"]),
            "content": _extract_body(msg),
        }
