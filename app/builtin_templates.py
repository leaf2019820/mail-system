"""内置邮件模板库。

每套预设包含：风格名、标题模板、HTML 正文模板、纯文本正文模板。
模板使用 Jinja2 变量：{{ company }} / {{ scene_name }} / {{ code }} / {{ ttl_minutes }}。

邮件 HTML 采用 table 布局 + 内联样式，兼容 QQ 邮箱、Gmail、163 等主流客户端。
"""

# 场景 → 中文名
SCENE_NAMES = {
    "register": "注册",
    "login": "登录",
    "reset": "找回密码",
    "change": "变更绑定",
}

ALL_SCENES = list(SCENE_NAMES.keys())

DEFAULT_PRESET = "minimal-blue"

BUILTIN_TEMPLATES: dict[str, dict[str, str]] = {
    # ==================== 简约蓝 ====================
    "minimal-blue": {
        "name": "简约蓝",
        "subject": "【{{company}}】{{scene_name}}验证码",
        "text": "您的{{scene_name}}验证码是：{{code}}，{{ttl_minutes}} 分钟内有效，请勿泄露给他人。",
        "html": """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>验证码</title></head>
<body style="margin:0; padding:0; background-color:#f5f6f8; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#f5f6f8; padding:24px 0;">
    <tr><td align="center">
      <table role="presentation" width="480" cellspacing="0" cellpadding="0" style="max-width:480px; width:100%; background-color:#ffffff; border-radius:12px; overflow:hidden; border:1px solid #e8e8ea;">
        <tr><td style="padding:32px 40px;">
          <p style="margin:0 0 8px; font-size:18px; font-weight:600; color:#1a1a1a;">{{ company }}</p>
          <p style="margin:0 0 24px; font-size:14px; color:#555;">您正在进行「{{ scene_name }}」操作，验证码如下：</p>
          <div style="background-color:#f0f4ff; border-radius:8px; text-align:center; padding:20px 0; margin-bottom:24px;">
            <span style="font-size:34px; font-weight:700; letter-spacing:10px; color:#2563eb;">{{ code }}</span>
          </div>
          <p style="margin:0 0 8px; font-size:13px; color:#888;">验证码 {{ ttl_minutes }} 分钟内有效，请勿泄露给他人。</p>
          <p style="margin:0; font-size:13px; color:#888;">如果这不是您本人的操作，请忽略本邮件。</p>
        </td></tr>
        <tr><td style="padding:16px 40px; background-color:#fafafa; font-size:12px; color:#b0b0b0;">本邮件由系统自动发送，请勿直接回复。</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>""",
    },
    # ==================== 商务灰 ====================
    "business-gray": {
        "name": "商务灰",
        "subject": "{{company}} · {{scene_name}}验证码通知",
        "text": "您正在{{scene_name}}，验证码：{{code}}（{{ttl_minutes}} 分钟内有效）。如非本人操作请忽略。",
        "html": """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>验证码</title></head>
<body style="margin:0; padding:0; background-color:#eef0f2; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#eef0f2; padding:28px 0;">
    <tr><td align="center">
      <table role="presentation" width="500" cellspacing="0" cellpadding="0" style="max-width:500px; width:100%; background-color:#ffffff; border-radius:4px; overflow:hidden; border:1px solid #d9dde2;">
        <tr><td style="background-color:#1f2937; padding:22px 40px;">
          <p style="margin:0; font-size:17px; font-weight:600; color:#ffffff; letter-spacing:0.5px;">{{ company }}</p>
          <p style="margin:4px 0 0; font-size:12px; color:#9ca3af;">安全验证通知</p>
        </td></tr>
        <tr><td style="padding:32px 40px 24px;">
          <p style="margin:0 0 20px; font-size:14px; color:#374151; line-height:1.7;">您好，您正在进行<strong style="color:#111827;">{{ scene_name }}</strong>操作。请使用以下验证码完成验证：</p>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:22px;">
            <tr><td align="center" style="background-color:#f3f4f6; border:1px solid #e5e7eb; border-radius:4px; padding:18px 0;">
              <span style="font-size:32px; font-weight:700; letter-spacing:8px; color:#111827; font-family:'Courier New',monospace;">{{ code }}</span>
            </td></tr>
          </table>
          <p style="margin:0 0 6px; font-size:13px; color:#6b7280;">验证码 {{ ttl_minutes }} 分钟内有效，超时请重新获取。</p>
          <p style="margin:0; font-size:13px; color:#6b7280;">为保障账号安全，请勿将验证码告知他人。</p>
        </td></tr>
        <tr><td style="padding:16px 40px; border-top:1px solid #e5e7eb; background-color:#fafbfc; font-size:12px; color:#9ca3af;">此邮件为系统自动发送，请勿回复。如非本人操作，请忽略本邮件。</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>""",
    },
    # ==================== 活力橙 ====================
    "vibrant-orange": {
        "name": "活力橙",
        "subject": "{{code}} 是你的{{scene_name}}验证码",
        "text": "你的{{scene_name}}验证码：{{code}}，{{ttl_minutes}} 分钟内有效，别告诉别人哦。",
        "html": """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>验证码</title></head>
<body style="margin:0; padding:0; background-color:#fff7ed; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#fff7ed; padding:28px 0;">
    <tr><td align="center">
      <table role="presentation" width="480" cellspacing="0" cellpadding="0" style="max-width:480px; width:100%; background-color:#ffffff; border-radius:16px; overflow:hidden; border:1px solid #fed7aa;">
        <tr><td style="background-color:#f97316; padding:26px 40px;">
          <p style="margin:0; font-size:20px; font-weight:700; color:#ffffff;">{{ company }}</p>
        </td></tr>
        <tr><td style="padding:34px 40px 26px;">
          <p style="margin:0 0 6px; font-size:22px; font-weight:700; color:#1f2937;">你好呀 👋</p>
          <p style="margin:0 0 24px; font-size:14px; color:#6b7280; line-height:1.7;">检测到你正在进行<strong style="color:#f97316;">{{ scene_name }}</strong>，这是你的专属验证码：</p>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:24px;">
            <tr><td align="center" style="background-color:#fff7ed; border:2px dashed #fb923c; border-radius:12px; padding:22px 0;">
              <span style="font-size:38px; font-weight:800; letter-spacing:12px; color:#ea580c;">{{ code }}</span>
            </td></tr>
          </table>
          <p style="margin:0 0 6px; font-size:13px; color:#9ca3af;">⏰ {{ ttl_minutes }} 分钟内有效，过期就要重新获取啦。</p>
          <p style="margin:0; font-size:13px; color:#9ca3af;">🔒 验证码就像密码，千万别告诉别人。</p>
        </td></tr>
        <tr><td style="padding:16px 40px; background-color:#fff7ed; font-size:12px; color:#fdba74;">这是系统自动发出的邮件，不用回复哦。</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>""",
    },
}


def preset_names() -> list[dict[str, str]]:
    """列出所有预设，供管理接口展示。"""
    return [{"key": key, "name": value["name"]} for key, value in BUILTIN_TEMPLATES.items()]
