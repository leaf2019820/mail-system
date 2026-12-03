"""验证码服务单元测试。"""

import pytest

from app.services.code_service import generate_code, hash_code


def test_generate_code_is_six_digits():
    code = generate_code()
    assert len(code) == 6
    assert code.isdigit()


def test_hash_is_stable_and_distinct():
    assert hash_code("123456") == hash_code("123456")
    assert hash_code("123456") != hash_code("654321")


@pytest.mark.asyncio
async def test_save_and_verify_ok(setup_env):
    app_id = setup_env.default_app.id
    await setup_env.code_service.save(app_id, "register", "a@b.com", "123456")
    ok, _ = await setup_env.code_service.verify(app_id, "register", "a@b.com", "123456")
    assert ok is True


@pytest.mark.asyncio
async def test_verify_wrong_then_correct(setup_env):
    app_id = setup_env.default_app.id
    await setup_env.code_service.save(app_id, "register", "a@b.com", "123456")
    ok, _ = await setup_env.code_service.verify(app_id, "register", "a@b.com", "999999")
    assert ok is False
    # 错误一次后，正确验证码仍可通过
    ok2, _ = await setup_env.code_service.verify(app_id, "register", "a@b.com", "123456")
    assert ok2 is True


@pytest.mark.asyncio
async def test_verify_is_one_time_use(setup_env):
    app_id = setup_env.default_app.id
    await setup_env.code_service.save(app_id, "register", "a@b.com", "123456")
    await setup_env.code_service.verify(app_id, "register", "a@b.com", "123456")
    ok, _ = await setup_env.code_service.verify(app_id, "register", "a@b.com", "123456")
    assert ok is False  # 验证码一次性使用


@pytest.mark.asyncio
async def test_verify_missing_code(setup_env):
    app_id = setup_env.default_app.id
    ok, msg = await setup_env.code_service.verify(app_id, "register", "x@y.com", "123456")
    assert ok is False
    assert "不存在或已过期" in msg


@pytest.mark.asyncio
async def test_codes_isolated_between_apps(setup_env):
    """验证码按应用隔离：应用 1 的验证码，应用 2 校验不到。"""
    await setup_env.code_service.save(1, "register", "a@b.com", "123456")
    ok, _ = await setup_env.code_service.verify(2, "register", "a@b.com", "123456")
    assert ok is False
