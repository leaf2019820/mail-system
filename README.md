# 验证码邮件系统

一个自研的**多应用验证码邮件系统**：多个网站 / 模块可共用一套发信能力，各自拥有独立的 API Key 和邮件模板。

基于 **Python 3.12 + FastAPI** 构建，异步架构，部署在自己的服务器上，不绑定任何邮件服务商。

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white">
  <img alt="SQLAlchemy" src="https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white">
  <img alt="Redis" src="https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-61%20passed-success">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-blue">
</p>

---

## 为什么做这个项目

中小项目常常有这样的痛点：

- 每个网站 / 模块都要发验证码，到处重复写 SMTP 代码
- 想换邮件服务商，要改一堆地方
- 发信没有限流，被刷了才发现
- 用户回复了邮件没人管，也不知道该关联到哪条业务

这个项目把「发信 + 收信 + 防刷 + 多应用隔离」收敛成一个独立服务：业务方只需要一个 HTTP 请求，其余全部由本服务负责。

---

## 核心特性

### 多应用接入

每个网站 / 模块对应一个「应用」，彼此完全隔离：

| 隔离维度 | 说明 |
|---------|------|
| 认证 | 各自独立的 `api_key`，互不可见 |
| 模板 | 每个应用可自定义 4 个场景的 HTML 邮件模板 |
| 验证码 | Redis key 按应用前缀隔离，A 应用的码在 B 应用校验必然失败 |
| 限流 | IP 与邮箱维度的配额按应用独立计算 |

首次启动会用 `.env` 里的 `API_KEY` 自动创建「默认应用」，老调用方零改动即可继续使用。

### 验证码安全

- 只存 **SHA256 哈希**，不落明文（Redis 与日志均如此）
- **一次性使用**：校验通过后立即删除
- **10 分钟过期**（可配置），过期自动失效
- **错误 5 次即作废**，防止暴力穷举
- 密钥比较使用 `secrets.compare_digest`，防时序攻击

### 四层防刷限流

| 层级 | 维度 | 默认值 |
|------|------|--------|
| 1 | 同邮箱重发间隔 | 60 秒 |
| 2 | 同邮箱每小时 | 5 次 |
| 3 | 同邮箱每日 | 20 次 |
| 4 | 同 IP 每小时 / 每日 | 30 / 100 次 |

全部基于 Redis 原子计数，按应用隔离，可逐项配置。

### 邮件收发

- **发信**：`aiosmtplib` 走标准 SMTP / STARTTLS，不绑定厂商；失败自动重试，间隔递增
- **收信**：`imaplib` + APScheduler 定时轮询，自动去重，通过 `In-Reply-To` 关联到原验证码邮件
- **回调**：解析到用户回复后，POST 回调业务系统，触发预设动作

### 运维能力

- **失败告警**：1 小时内失败达阈值推 webhook（钉钉 / 企微 / 飞书），带冷却节流防刷屏
- **用量统计**：按应用聚合发送量、成功 / 失败数、成功率
- **数据库自动迁移**：启动时检查缺失列并 `ALTER TABLE` 补齐，升级不用手动改库
- **备份脚本**：`mysqldump` + gzip + 保留策略，可直接挂 cron

### 管理后台

5 个页面，统一导航，登录状态全站共享：

| 页面 | 功能 |
|------|------|
| `/` | 控制台：系统状态、今日数据、快捷入口、最近动态 |
| `/admin` | 日志与统计：发送 / 回复日志、成功率面板 |
| `/admin/templates` | 应用与模板管理：创建应用、在线编辑模板、实时预览 |
| `/admin/test` | 发信测试：一键发测试邮件，快速验证 SMTP 配置 |
| `/admin/docs` | 使用文档：含 Python / Node 接入示例 |

登录使用管理员密钥换取会话 token，存于 Redis，**2 天滑动续期**，长期不用自动过期。

---

## 技术栈

| 层 | 技术 | 选型理由 |
|----|------|---------|
| Web 框架 | FastAPI | 异步、自带 OpenAPI 文档、类型校验 |
| ORM | SQLAlchemy 2.0（异步） | 同时支持 SQLite 与 MySQL |
| 缓存 | Redis | 验证码 TTL 与限流计数天然契合 |
| 发信 | aiosmtplib | 标准 SMTP，不绑定厂商 |
| 收信 | imaplib + APScheduler | 无需额外依赖，轮询足够 |
| 模板 | Jinja2 | `autoescape=True` 防 XSS |
| 数据库 | MySQL（生产）/ SQLite（开发） | 一条 `DATABASE_URL` 切换 |

---

## 快速开始

### 本地开发

```bash
git clone https://github.com/leaf2019820/mail-system.git
cd mail-system

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements-dev.txt
cp .env.example .env             # 至少填 API_KEY；发信还需填 SMTP 参数

uvicorn app.main:app --reload
```

打开 <http://127.0.0.1:8000/docs> 查看交互式 API 文档，
访问 <http://127.0.0.1:8000/> 进入控制台首页。

本地开发只需 Redis（可用 Docker 单独起）：

```bash
docker run -d -p 6379:6379 redis:7-alpine
```

### 运行测试

```bash
python -m pytest -q
# 61 passed
```

测试使用 `fakeredis` + 内存 SQLite 隔离，不依赖外部服务。

### Docker 部署

```bash
cp .env.example .env
vim .env                          # 填 API_KEY、MySQL 密码、SMTP/IMAP 参数
docker compose up -d --build
curl http://127.0.0.1:8000/health
```

一条命令自动完成：构建镜像 → 启动 MySQL 与 Redis → 自动建表 → 启动服务。

详细步骤见 **[部署说明](docs/部署说明.md)**。

> ⚠️ 部署只是让程序跑起来。**发验证码还需要配置 DNS 的 SPF / DKIM / DMARC**，
> 否则邮件大概率进垃圾箱。见 **[域名配置教程](docs/域名配置教程.md)**。

---

## 接入方式

### 1. 业务接口（`X-API-Key`）

```bash
# 发送验证码
curl -X POST http://127.0.0.1:8000/api/verify/send \
  -H "X-API-Key: ak_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","scene":"register"}'
```

```bash
# 校验验证码
curl -X POST http://127.0.0.1:8000/api/verify/check \
  -H "X-API-Key: ak_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","scene":"register","code":"123456"}'
```

`scene` 支持四种场景：`register`（注册）/ `login`（登录）/ `reset`（找回密码）/ `change`（变更绑定）。

Python 调用示例：

```python
import httpx

resp = httpx.post(
    "http://127.0.0.1:8000/api/verify/send",
    headers={"X-API-Key": "ak_xxxxxxxxxxxxxxxx"},
    json={"email": "user@example.com", "scene": "register"},
)
resp.raise_for_status()
```

### 2. 管理接口（`X-Admin-Key` 或会话 Token）

共 24 个路由，完整列表见 `/docs`。常用：

| 接口 | 说明 |
|------|------|
| `POST /api/auth/login` | 管理员登录，返回会话 token |
| `POST /api/apps` | 创建应用，返回该应用独立的 `api_key` |
| `GET /api/apps` | 应用列表 |
| `PATCH /api/apps/{id}/status` | 启用 / 禁用应用（禁用后 Key 立即 401） |
| `PUT /api/apps/{id}/templates/{scene}` | 更新某应用的模板 |
| `POST /api/apps/{id}/templates/{scene}/preview` | 预览模板渲染效果 |
| `POST /api/apps/{id}/apply-preset/{preset}` | 一键套用内置预设 |
| `GET /api/stats/overview?days=7` | 用量统计 |
| `POST /api/test/send` | 发送测试邮件 |
| `GET /api/logs/send` `/api/logs/reply` | 日志查询 |

---

## 项目结构

```
mail-system/
├── app/
│   ├── main.py                    # 应用入口（启动建表 + 初始化默认应用）
│   ├── config.py                  # 配置（pydantic-settings）
│   ├── database.py                # 数据库连接 + 轻量自动迁移
│   ├── models.py                  # ORM：App / EmailTemplate / 日志
│   ├── schemas.py                 # 请求 / 响应模型
│   ├── security.py                # require_app / require_admin
│   ├── deps.py                    # 依赖注入
│   ├── scheduler.py               # IMAP 收信定时任务
│   ├── builtin_templates.py       # 内置模板库（3 套风格）
│   ├── static/
│   │   └── common.js              # 前端公共逻辑（会话 + 请求封装）
│   ├── routers/
│   │   ├── verify.py              # 验证码发送 / 校验
│   │   ├── auth.py                # 管理员登录 / 登出 / 状态
│   │   ├── apps.py                # 应用与模板管理
│   │   ├── stats.py               # 用量统计
│   │   ├── logs.py                # 日志接口 + 后台页面
│   │   └── test_send.py           # 发信测试
│   └── services/
│       ├── code_service.py        # 验证码生成 / 存储 / 校验
│       ├── rate_limit.py          # 四层限流
│       ├── mailer.py              # SMTP 发信 + 重试
│       ├── receiver.py            # IMAP 收信 + 关联
│       ├── template_service.py    # 应用 / 模板 / 渲染
│       ├── session_service.py     # Redis 会话管理
│       ├── callback.py            # 业务回调
│       └── alert.py               # 失败告警
├── templates/                     # 后台页面 + 邮件模板
├── tests/                         # pytest 测试（61 个）
├── docs/                          # 文档
├── scripts/backup.sh              # 数据库备份脚本
├── docker-compose.yml
├── Dockerfile
└── nginx.conf                     # 反向代理配置示例
```

---

## 文档

- **[多应用接入指南](docs/多应用接入.md)** — 如何让其他网站 / 模块接入，如何自定义模板
- **[部署说明](docs/部署说明.md)** — Docker 与裸机两种部署方式
- **[域名配置教程](docs/域名配置教程.md)** — SPF / DKIM / DMARC 配置，让邮件不进垃圾箱
- **[运维手册](docs/运维手册.md)** — 备份、告警、日志排查、升级步骤

---

## 安全说明

- 生产环境务必把 `API_KEY` / `ADMIN_KEY` 改成强随机字符串
- `SMTP_PASSWORD`、`IMAP_PASSWORD` 等敏感信息**只放 `.env`**，已在 `.gitignore` 中排除
- 验证码只存哈希（SHA256），不落明文；应用之间验证码互相隔离
- 管理接口支持 `secrets.compare_digest` 常数时间比较，防时序攻击
- 邮件模板渲染启用 Jinja2 `autoescape`，防止模板注入

发现安全问题请通过 Issues 反馈，不要公开披露细节。

---

## 已知限制

- IMAP 为轮询模式，回复解析有一定延迟（默认 60 秒）
- 会话存于 Redis，Redis 重启会导致所有管理员需重新登录
- 暂不支持多租户自助注册，管理员密钥为全局共享
- 邮件模板变量固定为 `{{company}}` `{{scene_name}}` `{{code}}` `{{ttl_minutes}}`

---

## License

[MIT](LICENSE)
