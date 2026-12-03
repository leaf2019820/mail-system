"""发信测试接口测试。"""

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
async def test_send_via_admin_api(client, setup_env):
    app_id = setup_env.default_app.id
    resp = await client.post(
        "/api/test/send",
        json={"app_id": app_id, "email": "test@example.com", "scene": "register"},
        headers=ADMIN,
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert len(setup_env.mailer.sent) == 1
    assert setup_env.mailer.sent[0]["to"] == "test@example.com"


@pytest.mark.asyncio
async def test_test_send_writes_code(client, setup_env):
    """测试发信后，验证码可被 check 接口校验。"""
    app_id = setup_env.default_app.id
    await client.post(
        "/api/test/send",
        json={"app_id": app_id, "email": "flow@example.com", "scene": "login"},
        headers=ADMIN,
    )

    # 从 fake mailer 的文本里提取验证码
    import re

    text = setup_env.mailer.sent[-1]["text_content"]
    m = re.search(r"(\d{6})", text)
    assert m, "邮件正文应包含 6 位验证码"
    code = m.group(1)

    resp = await client.post(
        "/api/verify/check",
        json={"email": "flow@example.com", "scene": "login", "code": code},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_send_missing_app(client):
    resp = await client.post(
        "/api/test/send",
        json={"app_id": 99999, "email": "test@example.com", "scene": "register"},
        headers=ADMIN,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_send_requires_admin(client):
    resp = await client.post(
        "/api/test/send",
        json={"app_id": 1, "email": "test@example.com", "scene": "register"},
    )
    assert resp.status_code == 401
