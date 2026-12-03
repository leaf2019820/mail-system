"""页面加载测试。"""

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
async def test_admin_page(client):
    resp = await client.get("/admin")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]


@pytest.mark.asyncio
async def test_admin_templates_page(client):
    resp = await client.get("/admin/templates")
    assert resp.status_code == 200
    assert "邮件模板管理" in resp.text


@pytest.mark.asyncio
async def test_admin_docs_page(client):
    resp = await client.get("/admin/docs")
    assert resp.status_code == 200
    assert "使用文档" in resp.text
    assert "API Key" in resp.text


@pytest.mark.asyncio
async def test_home_page(client):
    resp = await client.get("/")
    assert resp.status_code == 200
    assert "管理员密钥" in resp.text


@pytest.mark.asyncio
async def test_admin_test_page(client):
    resp = await client.get("/admin/test")
    assert resp.status_code == 200
    assert "发信测试" in resp.text
