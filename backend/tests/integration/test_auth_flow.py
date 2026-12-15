"""Integration tests requiring a live MongoDB (skipped otherwise)."""

import os

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("RUN_INTEGRATION_TESTS"),
    reason="Set RUN_INTEGRATION_TESTS=1 with MongoDB available",
)


@pytest.mark.asyncio
async def test_register_login_roundtrip():
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        email = "integration@example.com"
        password = "SecurePass1!"
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": password,
                "full_name": "Integration User",
                "timezone": "UTC",
            },
        )
        # 201 or 409 if re-run
        assert reg.status_code in (201, 409)
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200
        tokens = login.json()
        assert "access_token" in tokens
        me = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["email"] == email
