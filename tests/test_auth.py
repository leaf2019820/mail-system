"""认证与会话测试。"""

import httpx
import pytest
import pytest_asyncio

from app.main import app

ADMIN_KEY = "test-key"


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_login_success(client):
    resp = await client.post("/api/auth/login", json={"admin_key": ADMIN_KEY})
    assert resp.status_code == 200
    data = resp.json()
    assert data["token"]
    assert data["expires_in"] > 0


@pytest.mark.asyncio
async def test_login_wrong_key(client):
    resp = await client.post("/api/auth/login", json={"admin_key": "wrong-key"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_bearer_token_authorizes_admin_api(client):
    login = await client.post("/api/auth/login", json={"admin_key": ADMIN_KEY})
    token = login.json()["token"]

    resp = await client.get(
        "/api/apps", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_invalid_bearer_rejected(client):
    resp = await client.get(
        "/api/apps", headers={"Authorization": "Bearer invalid-token"}
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_logout_invalidates_token(client):
    login = await client.post("/api/auth/login", json={"admin_key": ADMIN_KEY})
    token = login.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post("/api/auth/logout", headers=headers)
    assert resp.status_code == 200

    # 登出后同一 token 失效
    resp = await client.get("/api/apps", headers=headers)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_token(client):
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_with_token(client):
    login = await client.post("/api/auth/login", json={"admin_key": ADMIN_KEY})
    token = login.json()["token"]

    resp = await client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["authenticated"] is True


@pytest.mark.asyncio
async def test_admin_key_header_still_works(client):
    """程序调用仍可直接用 X-Admin-Key。"""
    resp = await client.get("/api/apps", headers={"X-Admin-Key": ADMIN_KEY})
    assert resp.status_code == 200
