"""Tests for password and PIN authentication flows."""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from examples.host_app.models import AppUser
from examples.host_app.schemas import AppUserCreate, AppUserUpdate
from hex_fastapi_core import (
    AuthConfig,
    LibraryConfig,
    PasswordLoginRequest,
    PinLoginRequest,
    UnauthorizedError,
    UserService,
    build_auth_router,
    create_access_token,
    register_exception_handlers,
)
from hex_fastapi_core.core.auth.security import decode_access_token


async def test_signup_returns_user_and_working_tokens(client: AsyncClient) -> None:
    resp = await client.post(
        "/auth/signup",
        json={
            "user_id": "new_user",
            "password": "strong-password-123",
            "pin": "5678",
            "full_name": "New User",
            "is_superuser": True,
            "is_active": False,
        },
    )
    assert resp.status_code == 201
    body = resp.json()

    user = body["user"]
    assert user["user_id"] == "new_user"
    assert user["full_name"] == "New User"
    assert user["is_superuser"] is False
    assert user["is_active"] is True
    assert "hashed_password" not in user
    assert "hashed_pin" not in user
    assert "password" not in user
    assert "pin" not in user

    token = body["token"]
    assert token["token_type"] == "bearer"
    assert token["auth_method"] == "password"
    assert token["access_token"]
    assert token["refresh_token"]

    # Issued access token works immediately
    me_resp = await client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {token['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user_id"] == "new_user"

    # Issued refresh token works
    refresh_resp = await client.post(
        "/auth/refresh",
        json={"refresh_token": token["refresh_token"]},
    )
    assert refresh_resp.status_code == 200

    # PIN supplied at signup works for PIN login
    pin_resp = await client.post(
        "/auth/login/pin",
        json={"user_id": "new_user", "pin": "5678"},
    )
    assert pin_resp.status_code == 200
    assert pin_resp.json()["auth_method"] == "pin"


async def test_signup_duplicate_and_validation_errors(client: AsyncClient) -> None:
    first = await client.post(
        "/auth/signup",
        json={"user_id": "dup_user", "password": "strong-password-123"},
    )
    assert first.status_code == 201

    dup = await client.post(
        "/auth/signup",
        json={"user_id": "dup_user", "password": "another-password-123"},
    )
    assert dup.status_code == 409

    blank_uid = await client.post(
        "/auth/signup",
        json={"user_id": "   ", "password": "strong-password-123"},
    )
    assert blank_uid.status_code == 422

    short_pw = await client.post(
        "/auth/signup",
        json={"user_id": "short_pw", "password": "123"},
    )
    assert short_pw.status_code == 422

    short_pin = await client.post(
        "/auth/signup",
        json={"user_id": "short_pin", "password": "strong-password-123", "pin": "12"},
    )
    assert short_pin.status_code == 422


async def test_signup_can_be_disabled(db_session: AsyncSession) -> None:
    async def get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    auth_config = AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!")
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(
        build_auth_router(
            auth_config=auth_config,
            get_db=get_db,
            user_service=UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser),
            enable_signup=False,
        )
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.post(
            "/auth/signup",
            json={"user_id": "blocked", "password": "strong-password-123"},
        )
        assert resp.status_code == 404


async def test_password_and_pin_login(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/users",
        json={
            "user_id": "alice",
            "password": "strong-password-123",
            "pin": "4829",
            "full_name": "Alice Example",
        },
    )
    assert create_resp.status_code == 201

    # 1. Login via user_id + password
    pw_login = await client.post(
        "/auth/login",
        json={"user_id": "alice", "password": "strong-password-123"},
    )
    assert pw_login.status_code == 200
    pw_token = pw_login.json()
    assert pw_token["token_type"] == "bearer"
    assert pw_token["auth_method"] == "password"

    me_resp = await client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {pw_token['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user_id"] == "alice"
    assert me_resp.json()["full_name"] == "Alice Example"

    # 2. Login via user_id + pin
    pin_login = await client.post(
        "/auth/login/pin",
        json={"user_id": "alice", "pin": "4829"},
    )
    assert pin_login.status_code == 200
    pin_token = pin_login.json()
    assert pin_token["auth_method"] == "pin"

    me_pin_resp = await client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {pin_token['access_token']}"},
    )
    assert me_pin_resp.status_code == 200
    assert me_pin_resp.json()["user_id"] == "alice"


async def test_invalid_credentials_and_missing_pin(client: AsyncClient) -> None:
    await client.post(
        "/users",
        json={"user_id": "bob", "password": "bob-password-123"},
    )

    bad_pw = await client.post(
        "/auth/login",
        json={"user_id": "bob", "password": "wrong"},
    )
    assert bad_pw.status_code == 401

    no_pin = await client.post(
        "/auth/login/pin",
        json={"user_id": "bob", "pin": "1234"},
    )
    assert no_pin.status_code == 401

    no_token = await client.get("/users/me")
    assert no_token.status_code == 401


async def test_refresh_token_flow_and_validation(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/users",
        json={
            "user_id": "carol",
            "password": "carol-password-123",
            "pin": "9876",
            "full_name": "Carol Example",
        },
    )
    assert create_resp.status_code == 201
    user_pk = create_resp.json()["id"]

    # Login returns both access_token and refresh_token
    login_resp = await client.post(
        "/auth/login",
        json={"user_id": "carol", "password": "carol-password-123"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["auth_method"] == "password"

    # Refresh token cannot be used directly as a Bearer access token
    refresh_as_access = await client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {tokens['refresh_token']}"},
    )
    assert refresh_as_access.status_code == 401

    # Access token cannot be used at /auth/refresh
    access_as_refresh = await client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["access_token"]},
    )
    assert access_as_refresh.status_code == 401

    # Valid refresh token yields a working new token pair
    refresh_resp = await client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    refreshed = refresh_resp.json()
    assert refreshed["access_token"]
    assert refreshed["refresh_token"]
    assert refreshed["auth_method"] == "password"

    me_resp = await client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {refreshed['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user_id"] == "carol"

    # Invalid refresh token is rejected
    bad_refresh = await client.post(
        "/auth/refresh",
        json={"refresh_token": "not-a-valid-jwt"},
    )
    assert bad_refresh.status_code == 401

    # Non-superuser cannot deactivate themselves via PATCH
    deactivate_resp = await client.patch(
        f"/users/{user_pk}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {refreshed['access_token']}"},
    )
    assert deactivate_resp.status_code == 403


async def test_logout_and_password_change_revoke_tokens(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/users",
        json={"user_id": "eve", "password": "eve-password-123"},
    )
    assert create_resp.status_code == 201
    user_pk = create_resp.json()["id"]

    login_resp = await client.post(
        "/auth/login",
        json={"user_id": "eve", "password": "eve-password-123"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()

    # Logout revokes both refresh and access tokens
    logout_resp = await client.post(
        "/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert logout_resp.status_code == 204

    assert (
        await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    ).status_code == 401
    assert (
        await client.get("/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    ).status_code == 401

    # Re-login and change password -> old tokens are revoked
    login2 = (
        await client.post(
            "/auth/login",
            json={"user_id": "eve", "password": "eve-password-123"},
        )
    ).json()
    patch_resp = await client.patch(
        f"/users/{user_pk}",
        json={"password": "eve-new-password-456"},
        headers={"Authorization": f"Bearer {login2['access_token']}"},
    )
    assert patch_resp.status_code == 200

    assert (
        await client.get("/users/me", headers={"Authorization": f"Bearer {login2['access_token']}"})
    ).status_code == 401
    assert (
        await client.post("/auth/refresh", json={"refresh_token": login2["refresh_token"]})
    ).status_code == 401


def test_decode_access_token_rejects_missing_token_type() -> None:
    config = AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!")
    raw_token = jwt.encode({"sub": "alice"}, config.secret_key, algorithm=config.algorithm)
    with pytest.raises(UnauthorizedError):
        decode_access_token(raw_token, config)


def test_build_auth_router_requires_at_least_one_endpoint() -> None:
    config = AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!")

    async def _dummy_db() -> AsyncGenerator[AsyncSession, None]:
        yield None  # type: ignore[misc]  # pragma: no cover

    with pytest.raises(ValueError, match="At least one auth endpoint"):
        build_auth_router(
            auth_config=config,
            get_db=_dummy_db,
            user_service=UserService(AppUser),
            enable_signup=False,
            enable_password_login=False,
            enable_pin_login=False,
            enable_refresh_token=False,
            enable_logout=False,
        )


def test_config_validation_and_reserved_claims() -> None:
    with pytest.raises(ValueError):
        AuthConfig(secret_key="too-short")

    with pytest.raises(ValueError, match="Unsupported JWT algorithm"):
        AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!", algorithm="none")

    config = AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!")
    with pytest.raises(ValueError, match="default_page_size cannot exceed max_page_size"):
        LibraryConfig(auth=config, default_page_size=300, max_page_size=100)

    # extra_claims cannot overwrite reserved claims like token_type or sub
    token = create_access_token(
        "alice",
        config,
        extra_claims={"token_type": "refresh", "sub": "evil", "role": "user"},
    )
    decoded = decode_access_token(token, config)
    assert decoded["sub"] == "alice"
    assert decoded["token_type"] == "access"
    assert decoded["role"] == "user"


def test_decode_access_token_rejects_expired_token() -> None:
    config = AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!")
    expired_payload = {
        "sub": "alice",
        "token_type": "access",
        "exp": datetime.now(UTC) - timedelta(minutes=5),
    }
    raw_token = jwt.encode(expired_payload, config.secret_key, algorithm=config.algorithm)
    with pytest.raises(UnauthorizedError, match="Invalid or expired token"):
        decode_access_token(raw_token, config)


async def test_inactive_user_cannot_authenticate(db_session: AsyncSession) -> None:
    service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    await service.create(
        db_session,
        AppUserCreate(
            user_id="inactive_u",
            password="strong-password-123",
            pin="1234",
            is_active=False,
        ),
    )

    with pytest.raises(UnauthorizedError, match="inactive"):
        await service.authenticate_password(db_session, "inactive_u", "strong-password-123")

    with pytest.raises(UnauthorizedError, match="inactive"):
        await service.authenticate_pin(db_session, "inactive_u", "1234")


def test_asymmetric_auth_config_requires_public_key_and_rejects_blank_user_id() -> None:
    with pytest.raises(ValueError, match="public_key is required"):
        AuthConfig(secret_key="a-very-long-private-key-placeholder-32-bytes!", algorithm="RS256")

    cfg = AuthConfig(
        secret_key="a-very-long-private-key-placeholder-32-bytes!",
        public_key="a-public-key-placeholder",
        algorithm="RS256",
    )
    assert cfg.public_key == "a-public-key-placeholder"

    with pytest.raises(ValueError, match="user_id must not be blank"):
        PasswordLoginRequest(user_id="   ", password="secret")

    with pytest.raises(ValueError, match="user_id must not be blank"):
        PinLoginRequest(user_id="  ", pin="1234")

    req = PasswordLoginRequest(user_id="  alice  ", password="secret")
    assert req.user_id == "alice"
