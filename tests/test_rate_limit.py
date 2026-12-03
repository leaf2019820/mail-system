"""限流器单元测试。"""

import pytest

from app.services.rate_limit import RateLimitError


@pytest.mark.asyncio
async def test_resend_interval_blocked(setup_env):
    limiter = setup_env.rate_limiter
    app_id = setup_env.default_app.id
    await limiter.check_and_mark(app_id, "a@b.com")  # 第一次放行
    with pytest.raises(RateLimitError):
        await limiter.check_and_mark(app_id, "a@b.com")  # 间隔内被拒


@pytest.mark.asyncio
async def test_different_emails_not_blocked(setup_env):
    limiter = setup_env.rate_limiter
    app_id = setup_env.default_app.id
    await limiter.check_and_mark(app_id, "a@b.com")
    await limiter.check_and_mark(app_id, "c@d.com")  # 不同邮箱互不影响


@pytest.mark.asyncio
async def test_different_apps_not_blocked(setup_env):
    limiter = setup_env.rate_limiter
    await limiter.check_and_mark(1, "a@b.com")
    await limiter.check_and_mark(2, "a@b.com")  # 不同应用互不影响


@pytest.mark.asyncio
async def test_ip_hourly_limit(setup_env):
    """同一 IP 换不同邮箱也会被 IP 维度拦截。"""
    from app.config import settings

    original = settings.code_ip_hourly_limit
    settings.code_ip_hourly_limit = 2
    try:
        limiter = setup_env.rate_limiter
        await limiter.check_and_mark(1, "a@b.com", ip="1.2.3.4")
        await limiter.check_and_mark(1, "c@d.com", ip="1.2.3.4")
        with pytest.raises(RateLimitError):
            await limiter.check_and_mark(1, "e@f.com", ip="1.2.3.4")
    finally:
        settings.code_ip_hourly_limit = original


@pytest.mark.asyncio
async def test_ip_limit_not_affect_other_ip(setup_env):
    from app.config import settings

    original = settings.code_ip_hourly_limit
    settings.code_ip_hourly_limit = 1
    try:
        limiter = setup_env.rate_limiter
        await limiter.check_and_mark(1, "a@b.com", ip="1.2.3.4")
        # 另一个 IP 不受影响
        await limiter.check_and_mark(1, "c@d.com", ip="5.6.7.8")
    finally:
        settings.code_ip_hourly_limit = original
