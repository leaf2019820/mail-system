"""数据库 ORM 模型。

多应用架构：
- App 表示一个接入方（网站/模块），各自持有独立的 api_key。
- EmailTemplate 存每个应用每个场景的邮件模板，按 (app_id, scene) 唯一。
- 验证码本身不落库，只存 Redis；这里只记录发送与回复日志。
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# SQLite 仅 INTEGER 类型支持自增主键；MySQL 用 BIGINT。
# 用 with_variant 让同一列在 SQLite 下自动降级为 INTEGER，生产 MySQL 保持 BIGINT。
BigIntPK = BigInteger().with_variant(Integer, "sqlite")


class App(Base):
    """接入应用（网站/模块）。每个应用一个独立 api_key。"""

    __tablename__ = "app"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64))                              # 应用名（也作文档里的品牌名）
    app_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # 应用标识，如 shop/blog
    api_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)  # 发信密钥
    status: Mapped[str] = mapped_column(String(16), default="active")          # active/disabled
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class EmailTemplate(Base):
    """邮件模板。每个应用每个场景一条。"""

    __tablename__ = "email_template"
    __table_args__ = (UniqueConstraint("app_id", "scene", name="uq_app_scene"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    app_id: Mapped[int] = mapped_column(BigIntPK, index=True)
    scene: Mapped[str] = mapped_column(String(32))                    # register/login/reset/change
    subject: Mapped[str] = mapped_column(String(255))                 # 标题模板，支持 {{ }} 变量
    html: Mapped[str] = mapped_column(Text)                           # HTML 正文模板
    text_content: Mapped[str] = mapped_column(Text)                   # 纯文本正文模板
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class EmailSendLog(Base):
    """验证码邮件发送日志。"""

    __tablename__ = "email_send_log"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    app_id: Mapped[int] = mapped_column(BigIntPK, index=True, default=0)  # 发送方应用 ID
    email: Mapped[str] = mapped_column(String(255), index=True)
    scene: Mapped[str] = mapped_column(String(32), index=True)  # register/login/reset/change
    code_hash: Mapped[str] = mapped_column(String(128))  # 验证码的 SHA256 摘要，绝不存明文
    message_id: Mapped[str] = mapped_column(String(255), default="", index=True)  # 发信 Message-ID，用于关联回复
    ip: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending/success/failed
    fail_reason: Mapped[str] = mapped_column(String(255), default="")
    sent_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class EmailReply(Base):
    """用户回复邮件记录。"""

    __tablename__ = "email_reply"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    message_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)  # 用 Message-ID 去重
    from_email: Mapped[str] = mapped_column(String(255), index=True)
    subject: Mapped[str] = mapped_column(String(255), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    matched_send_id: Mapped[int | None] = mapped_column(BigIntPK, nullable=True)  # 关联的验证码发送记录
    parsed_action: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(16), default="received")  # received/processed/failed
    received_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
