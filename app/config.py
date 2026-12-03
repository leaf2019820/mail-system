"""应用配置：从环境变量 / .env 文件读取。

所有配置项均通过环境变量注入，便于本地开发与服务器部署切换。
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- 应用基础 ----------
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = False

    # ---------- API 鉴权 ----------
    # 默认应用的发信密钥（首次启动会自动创建该应用）
    api_key: str = "change-me-to-a-long-random-string"
    # 管理接口密钥（创建应用、编辑模板等）；留空则复用 api_key
    admin_key: str = ""
    # 管理后台会话有效期（秒），默认 2 天，每次请求滑动续期
    session_ttl: int = 172800

    # ---------- 数据库 ----------
    database_url: str = "sqlite+aiosqlite:///./mail_system.db"

    # ---------- Redis ----------
    redis_url: str = "redis://127.0.0.1:6379/0"

    # ---------- 发信 SMTP ----------
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_ssl: bool = True
    mail_from: str = ""
    mail_from_name: str = "团队验证码"
    # 回信地址：留空则回信到发件地址；走「阿里云发信 + 个人邮箱收信」方案时，填能收信的邮箱
    mail_reply_to: str = ""

    # ---------- 收信 IMAP ----------
    imap_host: str = ""
    imap_port: int = 993
    imap_username: str = ""
    imap_password: str = ""
    imap_poll_interval: int = 60

    # ---------- 回调 ----------
    callback_url: str = ""
    callback_token: str = ""

    # ---------- 验证码策略 ----------
    code_ttl: int = 600            # 验证码有效期（秒）
    code_resend_interval: int = 60  # 同邮箱重发间隔（秒）
    code_hourly_limit: int = 5      # 同邮箱每小时上限
    code_daily_limit: int = 20      # 同邮箱每日上限
    code_max_attempts: int = 5      # 校验失败最大次数

    # ---------- IP 维度限流 ----------
    code_ip_hourly_limit: int = 30   # 同 IP 每小时上限
    code_ip_daily_limit: int = 100   # 同 IP 每日上限

    # ---------- 发信重试 ----------
    smtp_max_retries: int = 2        # 发送失败后额外重试次数
    smtp_retry_delay: float = 1.0    # 重试基础间隔（秒），按次数递增

    # ---------- 告警 ----------
    alert_webhook_url: str = ""      # 告警 webhook 地址（钉钉/企微/飞书通用）
    alert_fail_threshold: int = 5    # 1 小时内失败达到该次数触发告警
    alert_cooldown: int = 3600       # 同一应用告警冷却（秒）


settings = Settings()
