"""Tests for subclassed entity CRUD, validation, custom routes, and atomic transactions."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from examples.host_app.models import AppUser, Item
from examples.host_app.schemas import AppUserCreate, AppUserUpdate, ItemCreate, ItemUpdate
from examples.host_app.service import ItemService
from hex_fastapi_core import AlreadyExistsError, NotFoundError, UserService, ValidationError


async def test_subclassed_entity_crud_and_custom_route(client: AsyncClient) -> None:
    await client.post(
        "/users",
        json={"user_id": "owner1", "password": "owner-password-123"},
    )
    token = (
        await client.post(
            "/auth/login",
            json={"user_id": "owner1", "password": "owner-password-123"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Custom validation in ItemService -> 422
    bad_item = await client.post(
        "/items",
        json={"title": "Forbidden Task", "priority": 2},
        headers=headers,
    )
    assert bad_item.status_code == 422

    # Create valid item
    created = await client.post(
        "/items",
        json={"title": "Build core lib", "description": "Async CRUD", "priority": 1},
        headers=headers,
    )
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert created.json()["priority"] == 1

    # List owner's items
    listed = await client.get("/items", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Patch item
    patched = await client.patch(
        f"/items/{item_id}",
        json={"priority": 5},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["priority"] == 5

    # Custom route added onto returned router
    ping = await client.get("/items/health/ping", headers=headers)
    assert ping.status_code == 200
    assert ping.json() == {"status": "ok"}

    # Delete item
    deleted = await client.delete(f"/items/{item_id}", headers=headers)
    assert deleted.status_code == 204

    # Reading deleted item -> 404
    missing = await client.get(f"/items/{item_id}", headers=headers)
    assert missing.status_code == 404


async def test_item_ownership_isolation(client: AsyncClient) -> None:
    await client.post("/users", json={"user_id": "u1", "password": "u1-password-123"})
    await client.post("/users", json={"user_id": "u2", "password": "u2-password-123"})

    tok1 = (
        await client.post("/auth/login", json={"user_id": "u1", "password": "u1-password-123"})
    ).json()["access_token"]
    tok2 = (
        await client.post("/auth/login", json={"user_id": "u2", "password": "u2-password-123"})
    ).json()["access_token"]

    created = await client.post(
        "/items",
        json={"title": "Owner 1 item", "priority": 2},
        headers={"Authorization": f"Bearer {tok1}"},
    )
    item_id = created.json()["id"]

    # User 2 cannot read, update, or delete User 1's item
    h2 = {"Authorization": f"Bearer {tok2}"}
    assert (await client.get(f"/items/{item_id}", headers=h2)).status_code == 403
    assert (
        await client.patch(f"/items/{item_id}", json={"priority": 5}, headers=h2)
    ).status_code == 403
    assert (await client.delete(f"/items/{item_id}", headers=h2)).status_code == 403


async def test_crud_pagination_and_not_found(db_session: AsyncSession) -> None:
    user_service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    item_service = ItemService(Item)

    owner = await user_service.create(
        db_session,
        AppUserCreate(user_id="pag_owner", password="pag-password-123"),
    )
    for i in range(5):
        await item_service.create(
            db_session,
            ItemCreate(title=f"Item {i}", priority=(i % 5) + 1),
            owner_id=owner.id,
        )

    page1, total1 = await item_service.list_by_owner(db_session, owner.id, skip=0, limit=2)
    page2, total2 = await item_service.list_by_owner(db_session, owner.id, skip=2, limit=2)
    assert total1 == 5
    assert total2 == 5
    assert [it.title for it in page1] == ["Item 0", "Item 1"]
    assert [it.title for it in page2] == ["Item 2", "Item 3"]

    assert await item_service.get_optional(db_session, 999999) is None
    with pytest.raises(NotFoundError):
        await item_service.get(db_session, 999999)

    first_id = page1[0].id

    # commit=False on update and delete
    await item_service.update(
        db_session,
        first_id,
        ItemUpdate(title="Rolled back"),
        commit=False,
    )
    await db_session.rollback()
    refetched = await item_service.get(db_session, first_id)
    assert refetched.title == "Item 0"

    await item_service.delete(db_session, first_id, commit=False)
    await db_session.rollback()
    assert await item_service.get_optional(db_session, first_id) is not None


async def test_atomic_transaction_with_commit_false(db_session: AsyncSession) -> None:
    user_service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    item_service = ItemService(Item)

    user = await user_service.create(
        db_session,
        AppUserCreate(user_id="txuser", password="tx-password-123"),
        commit=False,
    )
    await item_service.create(
        db_session,
        ItemCreate(title="Pending item", priority=2),
        commit=False,
        owner_id=user.id,
    )

    # Simulate failure before commit -> rollback must undo both records
    await db_session.rollback()

    assert await user_service.get_by_user_id(db_session, "txuser") is None
    items, total = await item_service.list(db_session)
    assert total == 0
    assert items == []


async def test_crud_pagination_validation_and_savepoint_on_commit_false(
    db_session: AsyncSession,
) -> None:
    item_service = ItemService(Item)
    with pytest.raises(ValidationError, match="skip must be >= 0"):
        await item_service.list(db_session, skip=-1)
    with pytest.raises(ValidationError, match="limit must be >= 1"):
        await item_service.list(db_session, limit=0)

    user_service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    await user_service.create(
        db_session,
        AppUserCreate(user_id="savepoint_owner", password="sp-password-123"),
    )
    # Trigger IntegrityError directly on BaseCRUDService -> rolls back cleanly to AlreadyExistsError
    from hex_fastapi_core import UserBase
    from hex_fastapi_core.common.crud import BaseCRUDService

    raw_user_crud = BaseCRUDService[AppUser, UserBase, AppUserUpdate](AppUser)
    with pytest.raises(AlreadyExistsError):
        await raw_user_crud.create(
            db_session,
            UserBase(user_id="savepoint_owner"),
            hashed_password="x",
        )
    # Session remains usable after IntegrityError rollback
    assert await user_service.get_by_user_id(db_session, "savepoint_owner") is not None
