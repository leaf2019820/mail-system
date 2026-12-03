"""用量统计与告警/重试相关测试。"""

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
async def test_stats_empty(client):
    resp = await client.get("/api/stats/overview?days=7", headers=ADMIN)
    assert resp.status_code == 200
    data = resp.json()
    assert data["today_total"] == 0
    assert data["today_success_rate"] == 0.0
    assert data["by_app"] == []


@pytest.mark.asyncio
async def test_stats_after_send(client, setup_env):
    resp = await client.post(
        "/api/verify/send",
        json={"email": "stat@example.com", "scene": "register"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 200

    resp = await client.get("/api/stats/overview?days=7", headers=ADMIN)
    assert resp.status_code == 200
    data = resp.json()
    assert data["today_total"] == 1
    assert data["today_success"] == 1
    assert data["today_failed"] == 0
    assert data["today_success_rate"] == 1.0
    assert len(data["by_app"]) == 1
    assert data["by_app"][0]["app_name"] == setup_env.default_app.name


@pytest.mark.asyncio
async def test_stats_requires_admin(client):
    resp = await client.get("/api/stats/overview")
    assert resp.status_code == 401
