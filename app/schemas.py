"""Pydantic 请求/响应模型。"""

import re
from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ==================== 验证码 ====================

class VerifyScene(str, Enum):
    """验证码业务场景。"""

    register = "register"  # 注册
    login = "login"        # 登录
    reset = "reset"        # 找回密码
    change = "change"      # 变更/绑定


class SendCodeRequest(BaseModel):
    email: EmailStr
    scene: VerifyScene = VerifyScene.register


class CheckCodeRequest(BaseModel):
    email: EmailStr
    scene: VerifyScene
    code: str = Field(min_length=4, max_length=6, description="验证码")


class SendCodeResponse(BaseModel):
    ok: bool
    message: str


class CheckCodeResponse(BaseModel):
    ok: bool
    message: str


# ==================== 应用管理 ====================

class AppCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64, description="应用名称（也作为邮件里的品牌名）")
    app_key: str = Field(
        min_length=1,
        max_length=64,
        description="应用标识，如 shop / blog",
    )
    preset: str = Field(default="minimal-blue", description="内置模板预设")

    @field_validator("app_key")
    @classmethod
    def _validate_app_key(cls, v: str) -> str:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", v):
            raise ValueError("应用标识只能包含英文、数字、下划线或连字符")
        return v


class AppResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    app_key: str
    api_key: str
    status: str
    created_at: datetime | None = None


class AppUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64, description="应用名称（邮件里的品牌名）")


class AppStatusRequest(BaseModel):
    status: Literal["active", "disabled"] = Field(description="启用或禁用")


# ==================== 用量统计 ====================

class AppStats(BaseModel):
    app_id: int
    app_name: str
    total: int
    success: int
    failed: int
    success_rate: float


class StatsOverview(BaseModel):
    days: int
    today_total: int
    today_success: int
    today_failed: int
    today_success_rate: float
    range_total: int
    by_app: list[AppStats]


# ==================== 模板管理 ====================

class TemplateUpdateRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    html: str = Field(min_length=1)
    text_content: str = Field(min_length=1)


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    app_id: int
    scene: str
    subject: str
    html: str
    text_content: str
    updated_at: datetime | None = None


class TemplatePreviewRequest(BaseModel):
    subject: str
    html: str
    text_content: str = ""
    company: str = "示例应用"
    code: str = "123456"
    ttl_minutes: int = 10


class TemplatePreviewResponse(BaseModel):
    subject: str
    html: str
    text: str


# ==================== 认证 ====================

class LoginRequest(BaseModel):
    admin_key: str = Field(min_length=1, description="管理员密钥")


class LoginResponse(BaseModel):
    token: str
    expires_in: int


# ==================== 发信测试 ====================

class TestSendRequest(BaseModel):
    app_id: int
    email: EmailStr
    scene: VerifyScene = VerifyScene.register


class TestSendResponse(BaseModel):
    ok: bool
    message: str
