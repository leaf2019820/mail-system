"""应用与模板管理接口测试。"""

import httpx
import pytest
import pytest_asyncio

from app.main import app

ADMIN = {"X-Admin-Key": "test-key"}


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_presets(client):
    resp = await client.get("/api/apps/presets", headers=ADMIN)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 3
    assert any(p["key"] == "minimal-blue" for p in data)


@pytest.mark.asyncio
async def test_custom_admin_key(client):
    """自定义 ADMIN_KEY 生效；旧 API_KEY 不再具备管理权限。"""
    from app.config import settings

    original = settings.admin_key
    settings.admin_key = "test-admin-key"
    try:
        # 新管理 key 通过
        resp = await client.get("/api/apps", headers={"X-Admin-Key": "test-admin-key"})
        assert resp.status_code == 200

        # 错误 key 拒绝
        resp = await client.get("/api/apps", headers={"X-Admin-Key": "wrong"})
        assert resp.status_code == 401

        # 旧的 API_KEY 不能再当管理 key
        resp = await client.get("/api/apps", headers={"X-Admin-Key": "test-key"})
        assert resp.status_code == 401
    finally:
        settings.admin_key = original


@pytest.mark.asyncio
async def test_requires_admin(client):
    resp = await client.get("/api/apps")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_app_and_templates(client, setup_env):
    resp = await client.post(
        "/api/apps",
        json={"name": "商城", "app_key": "shop", "preset": "vibrant-orange"},
        headers=ADMIN,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "商城"
    assert data["api_key"].startswith("ak_")
    app_id = data["id"]

    # 4 个场景的模板已自动生成
    resp = await client.get(f"/api/apps/{app_id}/templates", headers=ADMIN)
    assert resp.status_code == 200
    templates = resp.json()
    assert len(templates) == 4
    assert {t["scene"] for t in templates} == {"register", "login", "reset", "change"}


@pytest.mark.asyncio
async def test_duplicate_app_key_rejected(client, setup_env):
    payload = {"name": "重复", "app_key": "dup"}
    await client.post("/api/apps", json=payload, headers=ADMIN)
    resp = await client.post("/api/apps", json=payload, headers=ADMIN)
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_update_template(client, setup_env):
    app_id = setup_env.default_app.id
    resp = await client.put(
        f"/api/apps/{app_id}/templates/register",
        json={
            "subject": "自定义标题 {{code}}",
            "html": "<p>{{ code }}</p>",
            "text_content": "{{ code }}",
        },
        headers=ADMIN,
    )
    assert resp.status_code == 200
    assert resp.json()["subject"] == "自定义标题 {{code}}"


@pytest.mark.asyncio
async def test_preview_template(client, setup_env):
    app_id = setup_env.default_app.id
    resp = await client.post(
        f"/api/apps/{app_id}/templates/register/preview",
        json={
            "subject": "标题 {{code}}",
            "html": "<b>{{ code }}</b>",
            "text_content": "{{ code }}",
            "code": "888888",
        },
        headers=ADMIN,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["subject"] == "标题 888888"
    assert "888888" in data["html"]


@pytest.mark.asyncio
async def test_apply_preset(client, setup_env):
    app_id = setup_env.default_app.id
    resp = await client.post(
        f"/api/apps/{app_id}/apply-preset/business-gray", headers=ADMIN
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


@pytest.mark.asyncio
async def test_invalid_app_key_rejected(client):
    """应用标识含中文时拒绝，并返回中文提示。"""
    resp = await client.post(
        "/api/apps",
        json={"name": "测试", "app_key": "测试"},
        headers=ADMIN,
    )
    assert resp.status_code == 422
    text = resp.text
    assert "应用标识只能包含英文" in text


@pytest.mark.asyncio
async def test_multi_app_isolation(client, setup_env):
    """两个应用的 API Key 互不通用，验证码也互相隔离。"""
    r1 = await client.post(
        "/api/apps", json={"name": "A", "app_key": "app-a"}, headers=ADMIN
    )
    r2 = await client.post(
        "/api/apps", json={"name": "B", "app_key": "app-b"}, headers=ADMIN
    )
    app_a, app_b = r1.json(), r2.json()

    # 给 A 应用写入已知验证码
    await setup_env.code_service.save(app_a["id"], "register", "u@example.com", "111111")

    # A 用自己 key 校验成功
    resp = await client.post(
        "/api/verify/check",
        json={"email": "u@example.com", "scene": "register", "code": "111111"},
        headers={"X-API-Key": app_a["api_key"]},
    )
    assert resp.status_code == 200

    # B 用自己 key 校验 A 的验证码失败（隔离）
    await setup_env.code_service.save(app_a["id"], "register", "u@example.com", "222222")
    resp = await client.post(
        "/api/verify/check",
        json={"email": "u@example.com", "scene": "register", "code": "222222"},
        headers={"X-API-Key": app_b["api_key"]},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_new_app_can_send_with_own_key(client, setup_env):
    """新建应用用自己的 key 能发信，且发件显示名是应用名。"""
    resp = await client.post(
        "/api/apps",
        json={"name": "博客", "app_key": "blog", "preset": "minimal-blue"},
        headers=ADMIN,
    )
    api_key = resp.json()["api_key"]

    resp = await client.post(
        "/api/verify/send",
        json={"email": "reader@example.com", "scene": "login"},
        headers={"X-API-Key": api_key},
    )
    assert resp.status_code == 200
    assert setup_env.mailer.sent[-1]["from_name"] == "博客"


@pytest.mark.asyncio
async def test_rename_app(client, setup_env):
    """修改应用名称后，发信时的品牌名同步更新。"""
    app_id = setup_env.default_app.id
    resp = await client.patch(
        f"/api/apps/{app_id}",
        json={"name": "新品牌名"},
        headers=ADMIN,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "新品牌名"

    resp = await client.post(
        "/api/verify/send",
        json={"email": "rename@example.com", "scene": "register"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 200
    assert setup_env.mailer.sent[-1]["from_name"] == "新品牌名"


@pytest.mark.asyncio
async def test_rename_missing_app(client):
    resp = await client.patch(
        "/api/apps/99999", json={"name": "不存在"}, headers=ADMIN
    )
    assert resp.status_code == 404
