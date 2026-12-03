"""验证码接口集成测试。"""

import httpx
import pytest
import pytest_asyncio

from app.main import app


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_send_requires_api_key(client):
    resp = await client.post(
        "/api/verify/send", json={"email": "a@b.com", "scene": "register"}
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_send_ok(client, setup_env):
    resp = await client.post(
        "/api/verify/send",
        json={"email": "a@b.com", "scene": "register"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert len(setup_env.mailer.sent) == 1
    assert setup_env.mailer.sent[0]["to"] == "a@b.com"
    # 发件显示名使用应用名
    assert setup_env.mailer.sent[0]["from_name"] == setup_env.default_app.name


@pytest.mark.asyncio
async def test_send_rate_limited(client, setup_env):
    headers = {"X-API-Key": "test-key"}
    await client.post(
        "/api/verify/send",
        json={"email": "a@b.com", "scene": "register"},
        headers=headers,
    )
    resp = await client.post(
        "/api/verify/send",
        json={"email": "a@b.com", "scene": "register"},
        headers=headers,
    )
    assert resp.status_code == 429


@pytest.mark.asyncio
async def test_check_ok(client, setup_env):
    app_id = setup_env.default_app.id
    await setup_env.code_service.save(app_id, "register", "a@b.com", "123456")
    resp = await client.post(
        "/api/verify/check",
        json={"email": "a@b.com", "scene": "register", "code": "123456"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


@pytest.mark.asyncio
async def test_check_wrong(client, setup_env):
    app_id = setup_env.default_app.id
    await setup_env.code_service.save(app_id, "register", "a@b.com", "123456")
    resp = await client.post(
        "/api/verify/check",
        json={"email": "a@b.com", "scene": "register", "code": "999999"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
