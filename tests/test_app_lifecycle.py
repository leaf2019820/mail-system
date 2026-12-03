"""应用禁用与删除测试。"""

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
async def test_disable_app_blocks_send(client, setup_env):
    """禁用应用后，其 API Key 立即失效（401）。"""
    app_id = setup_env.default_app.id
    resp = await client.patch(
        f"/api/apps/{app_id}/status", json={"status": "disabled"}, headers=ADMIN
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "disabled"

    resp = await client.post(
        "/api/verify/send",
        json={"email": "x@y.com", "scene": "register"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_enable_app_restores(client, setup_env):
    app_id = setup_env.default_app.id
    await client.patch(
        f"/api/apps/{app_id}/status", json={"status": "disabled"}, headers=ADMIN
    )
    await client.patch(
        f"/api/apps/{app_id}/status", json={"status": "active"}, headers=ADMIN
    )
    resp = await client.post(
        "/api/verify/send",
        json={"email": "x@y.com", "scene": "register"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_delete_app(client, setup_env):
    resp = await client.post(
        "/api/apps", json={"name": "临时应用", "app_key": "tmp-app"}, headers=ADMIN
    )
    app_id = resp.json()["id"]

    resp = await client.delete(f"/api/apps/{app_id}", headers=ADMIN)
    assert resp.status_code == 200
    assert resp.json()["ok"] is True

    # 列表里已不存在
    resp = await client.get("/api/apps", headers=ADMIN)
    assert all(a["id"] != app_id for a in resp.json())

    # 模板也一并删除
    resp = await client.get(f"/api/apps/{app_id}/templates", headers=ADMIN)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_default_app_protected(client, setup_env):
    app_id = setup_env.default_app.id
    resp = await client.delete(f"/api/apps/{app_id}", headers=ADMIN)
    assert resp.status_code == 400
    assert "默认应用不能删除" in resp.text


@pytest.mark.asyncio
async def test_delete_missing_app(client):
    resp = await client.delete("/api/apps/99999", headers=ADMIN)
    assert resp.status_code == 404
