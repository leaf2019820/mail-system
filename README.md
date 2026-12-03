# 验证码邮件系统

一个自研的**多应用验证码邮件系统**：多个网站 / 模块可共用一套发信能力，各自拥有独立的 API Key 和邮件模板。基于 Python 3.12 + FastAPI 构建，部署在自己的服务器上。

## 功能特性

- **多应用接入**：每个网站/模块一个独立 API Key，模板、验证码、限流按应用隔离
- **应用生命周期**：创建 / 改名 / 禁用 / 删除（默认应用受保护）
- **模板自定义**：内置 3 套风格，支持每个应用在线编辑 HTML 模板并实时预览
- **验证码发送**：注册 / 登录 / 找回密码 / 变更绑定四种场景
- **验证码校验**：一次性使用、10 分钟过期、错误 5 次作废、只存哈希不存明文
- **四层防刷限流**：IP 每小时/每日 + 邮箱重发间隔/每小时/每日（按应用隔离）
- **发信重试**：SMTP 失败自动重试，间隔递增
- **失败告警**：1 小时内失败达阈值推 webhook（钉钉/企微），带冷却节流
- **用量统计**：按应用聚合发送量、成功/失败数、成功率
- **邮件接收**：IMAP 定时拉取用户回复，自动去重、关联原验证码邮件
- **自动回调**：解析到回复后，HTTP 回调你的业务系统触发预设动作
- **日志与页面**：日志页（含统计面板）/ 模板管理 / 使用文档，统一导航
- **数据库自动迁移**：启动自动补列，升级不用手动改库
- **备份脚本**：mysqldump + 保留策略
- **登录会话**：管理员密钥登录，会话 2 天滑动续期，过期自动失效
- **控制台首页**：系统状态 + 今日数据 + 快捷入口 + 最近动态
- **发信测试**：后台一键发测试邮件，快速验证 SMTP 与模板配置
- **安全鉴权**：业务接口用 `X-API-Key`；管理接口支持 `X-Admin-Key` 或登录会话

## 技术栈

| 层 | 技术 |
|----|------|
| Web 框架 | FastAPI（异步） |
| 发信 | aiosmtplib（标准 SMTP，不绑定厂商） |
| 收信 | imaplib（IMAP 轮询）+ APScheduler |
| 缓存 | Redis（验证码 + 限流） |
| 数据库 | MySQL（生产）/ SQLite（本地开发），SQLAlchemy 2.0 异步 |
| 模板 | Jinja2 |

## 目录结构

```
邮件系统/
├── app/
│   ├── main.py                  # 应用入口（启动时初始化默认应用）
│   ├── config.py                # 配置
│   ├── database.py              # 数据库连接
│   ├── models.py                # ORM：App / EmailTemplate / 日志
│   ├── schemas.py               # 请求/响应模型
│   ├── security.py              # require_app / require_admin
│   ├── deps.py                  # 依赖注入
│   ├── scheduler.py             # IMAP 收信定时任务
│   ├── builtin_templates.py     # 内置模板库（3 套风格）
│   ├── routers/
│   │   ├── verify.py            # 验证码接口（按应用隔离）
│   │   ├── apps.py              # 应用与模板管理接口
│   │   └── logs.py              # 日志接口 + 页面
│   └── services/
│       ├── code_service.py      # 验证码生成/存储/校验
│       ├── rate_limit.py        # 限流防刷
│       ├── mailer.py            # 邮件发送
│       ├── template_service.py  # 应用/模板/渲染
│       ├── receiver.py          # 邮件接收
│       └── callback.py          # 业务回调
├── templates/                   # 管理页面
├── tests/                       # pytest 测试（27 个）
├── docs/                        # 文档
├── docker-compose.yml
└── Dockerfile
```

## 快速开始（本地开发）

```bash
pip install -r requirements-dev.txt
cp .env.example .env      # 至少配置 API_KEY
uvicorn app.main:app --reload
# 打开 http://127.0.0.1:8000/docs
python -m pytest -q
```

## API 概览

### 业务接口（`X-API-Key`）

| 接口 | 说明 |
|------|------|
| `POST /api/verify/send` | 发送验证码 |
| `POST /api/verify/check` | 校验验证码 |

```bash
curl -X POST http://127.0.0.1:8000/api/verify/send \
  -H "X-API-Key: 你的应用密钥" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","scene":"register"}'
```

`scene`：`register` / `login` / `reset` / `change`。

### 管理接口（`X-Admin-Key`）

| 接口 | 说明 |
|------|------|
| `POST /api/auth/login` | 管理员登录（返回会话 token） |
| `POST /api/auth/logout` | 退出登录 |
| `GET /api/auth/me` | 查询登录状态 |
| `GET /api/apps/presets` | 内置模板预设列表 |
| `POST /api/apps` | 创建应用（返回独立 api_key） |
| `GET /api/apps` | 应用列表 |
| `PATCH /api/apps/{id}` | 修改应用名称 |
| `PATCH /api/apps/{id}/status` | 启用 / 禁用应用 |
| `DELETE /api/apps/{id}` | 删除应用（默认应用不可删） |
| `GET /api/apps/{id}/templates` | 某应用的模板列表 |
| `PUT /api/apps/{id}/templates/{scene}` | 更新模板 |
| `POST /api/apps/{id}/templates/{scene}/preview` | 预览模板 |
| `POST /api/apps/{id}/apply-preset/{preset}` | 一键套用预设 |
| `GET /api/stats/overview?days=7` | 用量统计 |
| `POST /api/test/send` | 发送测试邮件 |
| `GET /api/activity/recent` | 最近动态 |
| `GET /api/logs/send` / `reply` | 日志查询 |

### 管理后台

| 页面 | 说明 |
|------|------|
| `/` | 控制台首页（登录 / 数据概览 / 快捷入口 / 最近动态） |
| `/admin` | 日志与统计 |
| `/admin/templates` | 应用与模板管理 |
| `/admin/test` | 发信测试 |
| `/admin/docs` | 使用文档 |

## 文档索引

- **[多应用接入指南](docs/多应用接入.md)**：如何让其他网站/模块接入，如何自定义模板
- **[运维手册](docs/运维手册.md)**：备份、告警、日志排查、升级步骤
- **[部署说明](docs/部署说明.md)**：Docker 部署
- **[域名配置教程](docs/域名配置教程.md)**：SPF / DKIM / DMARC 配置

## 安全提醒

- 生产环境务必把 `API_KEY` / `ADMIN_KEY` 改成强随机字符串
- `SMTP_PASSWORD`、`IMAP_PASSWORD` 等敏感信息只放 `.env`，不要提交仓库
- 验证码只存哈希（SHA256），不落明文；应用之间验证码互相隔离
