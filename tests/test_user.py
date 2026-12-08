"""Tests for User CRUD and schema/hash isolation."""

from collections.abc import AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from examples.host_app.models import AppUser
from examples.host_app.schemas import AppUserCreate, AppUserRead, AppUserUpdate
from hex_fastapi_core import (
    AuthConfig,
    UserService,
    build_auth_router,
    build_get_current_user,
    build_user_router,
    register_exception_handlers,
)


async def test_user_crud_and_no_hash_leak(client: AsyncClient) -> None:
    # Public registration ignores is_superuser=True
    create_resp = await client.post(
        "/users",
        json={
            "user_id": "charlie",
            "password": "charlie-password-123",
            "pin": "9988",
            "full_name": "Charlie",
            "is_superuser": True,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert "hashed_password" not in created
    assert "hashed_pin" not in created
    assert "password" not in created
    assert "pin" not in created
    assert created["full_name"] == "Charlie"
    assert created["is_superuser"] is False

    # Duplicate user_id -> 409 Conflict
    dup_resp = await client.post(
        "/users",
        json={"user_id": "charlie", "password": "another-password-123"},
    )
    assert dup_resp.status_code == 409

    token = (
        await client.post(
            "/auth/login",
            json={"user_id": "charlie", "password": "charlie-password-123"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Non-superuser cannot list all users
    list_resp = await client.get("/users", headers=headers)
    assert list_resp.status_code == 403

    # Non-superuser cannot escalate privileges
    escalate_resp = await client.patch(
        f"/users/{created['id']}",
        json={"is_superuser": True},
        headers=headers,
    )
    assert escalate_resp.status_code == 403

    # Self-read and self-update succeed
    get_resp = await client.get(f"/users/{created['id']}", headers=headers)
    assert get_resp.status_code == 200

    patch_resp = await client.patch(
        f"/users/{created['id']}",
        json={"full_name": "Charlie Updated", "pin": "1122"},
        headers=headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["full_name"] == "Charlie Updated"

    # PIN change rotated token_version, so old token is revoked
    assert (await client.get("/users/me", headers=headers)).status_code == 401

    # Verify updated PIN works and yields a fresh valid token
    pin_resp = await client.post(
        "/auth/login/pin",
        json={"user_id": "charlie", "pin": "1122"},
    )
    assert pin_resp.status_code == 200
    fresh_headers = {"Authorization": f"Bearer {pin_resp.json()['access_token']}"}

    del_resp = await client.delete(f"/users/{created['id']}", headers=fresh_headers)
    assert del_resp.status_code == 204


async def test_user_service_set_pin(db_session: AsyncSession) -> None:
    service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    user = await service.create(
        db_session,
        AppUserCreate(user_id="dana", password="dana-password-123"),
    )
    assert user.hashed_pin is None

    await service.set_pin(db_session, user.id, "5678")
    authed = await service.authenticate_pin(db_session, "dana", "5678")
    assert authed.id == user.id

    await service.set_pin(db_session, user.id, None)
    assert user.hashed_pin is None


async def test_superuser_routes_and_closed_registration(db_session: AsyncSession) -> None:
    service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    await service.create(
        db_session,
        AppUserCreate(
            user_id="admin",
            password="admin-password-123",
            is_superuser=True,
        ),
    )
    regular = await service.create(
        db_session,
        AppUserCreate(user_id="user1", password="user1-password-123"),
    )

    async def get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    auth_config = AuthConfig(secret_key="a-very-long-test-secret-key-32-bytes!")
    get_current_user = build_get_current_user(
        auth_config=auth_config,
        get_db=get_db,
        user_service=service,
    )
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(
        build_auth_router(auth_config=auth_config, get_db=get_db, user_service=service)
    )
    app.include_router(
        build_user_router(
            service=service,
            get_db=get_db,
            get_current_user=get_current_user,
            create_schema=AppUserCreate,
            update_schema=AppUserUpdate,
            read_schema=AppUserRead,
            allow_public_registration=False,
        )
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        user_tok = (
            await ac.post(
                "/auth/login",
                json={"user_id": "user1", "password": "user1-password-123"},
            )
        ).json()["access_token"]
        admin_tok = (
            await ac.post(
                "/auth/login",
                json={"user_id": "admin", "password": "admin-password-123"},
            )
        ).json()["access_token"]

        # Closed registration rejects unauthenticated and non-superuser creation
        assert (
            await ac.post("/users", json={"user_id": "x", "password": "x-password-123"})
        ).status_code == 401
        assert (
            await ac.post(
                "/users",
                json={"user_id": "x", "password": "x-password-123"},
                headers={"Authorization": f"Bearer {user_tok}"},
            )
        ).status_code == 403

        # Superuser can create, list, and update other users
        created = await ac.post(
            "/users",
            json={"user_id": "user2", "password": "user2-password-123"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert created.status_code == 201

        listed = await ac.get("/users", headers={"Authorization": f"Bearer {admin_tok}"})
        assert listed.status_code == 200
        assert listed.json()["total"] == 3

        # Regular user cannot access another user
        assert (
            await ac.get(
                f"/users/{created.json()['id']}",
                headers={"Authorization": f"Bearer {user_tok}"},
            )
        ).status_code == 403

        # Superuser can deactivate regular user -> their token is rejected
        deactivated = await ac.patch(
            f"/users/{regular.id}",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert deactivated.status_code == 200
        assert (
            await ac.get("/users/me", headers={"Authorization": f"Bearer {user_tok}"})
        ).status_code == 401


@pytest.mark.parametrize("bad_filter", ["nonexistent_field"])
async def test_crud_invalid_filter_raises(db_session: AsyncSession, bad_filter: str) -> None:
    service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    filters: dict[str, str] = {bad_filter: "val"}
    with pytest.raises(ValueError, match="Invalid filter field"):
        await service.list(db_session, **filters)  # type: ignore[arg-type]


async def test_user_router_guardrails_and_null_password_pin_edge_cases(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)

    async def _dummy_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session  # pragma: no cover

    with pytest.raises(ValueError, match="get_current_user is required"):
        build_user_router(service=service, get_db=_dummy_db)

    with pytest.raises(ValueError, match="Invalid pagination bounds"):
        build_user_router(
            service=service,
            get_db=_dummy_db,
            require_auth=False,
            default_page_size=100,
            max_page_size=50,
        )

    with pytest.raises(ValueError, match="user_id must not be blank"):
        AppUserCreate(user_id="   ", password="valid-password-123")

    # Create user with PIN, then clear PIN and reject null password via PATCH
    created = await client.post(
        "/users",
        json={"user_id": "frank", "password": "frank-password-123", "pin": "4321"},
    )
    assert created.status_code == 201
    user_pk = created.json()["id"]

    tok = (
        await client.post(
            "/auth/login",
            json={"user_id": "frank", "password": "frank-password-123"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    null_pw = await client.patch(
        f"/users/{user_pk}",
        json={"password": None},
        headers=headers,
    )
    assert null_pw.status_code == 422

    clear_pin = await client.patch(
        f"/users/{user_pk}",
        json={"pin": None},
        headers=headers,
    )
    assert clear_pin.status_code == 200

    # Old token revoked and PIN login fails
    assert (await client.get("/users/me", headers=headers)).status_code == 401
    assert (
        await client.post("/auth/login/pin", json={"user_id": "frank", "pin": "4321"})
    ).status_code == 401
