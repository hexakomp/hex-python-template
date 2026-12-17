"""Item router factory + custom route extension."""

from collections.abc import AsyncGenerator, Callable
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from examples.host_app.features.items.schemas import ItemCreate, ItemRead, ItemUpdate
from examples.host_app.features.items.service import ItemService
from hex_fastapi_core.core import ForbiddenError, PaginatedResponse


def _assert_owner_or_superuser(item_owner_id: int, current_user: Any) -> None:
    if not getattr(current_user, "is_superuser", False) and item_owner_id != current_user.id:
        raise ForbiddenError("Not enough permissions to access this item")


def build_item_router(
    *,
    service: ItemService,
    get_db: Callable[[], AsyncGenerator[AsyncSession, None]],
    get_current_user: Callable[..., Any],
    prefix: str = "/items",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["items"])

    @router.get("", response_model=PaginatedResponse[ItemRead])
    async def list_my_items(
        skip: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=200),
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> PaginatedResponse[ItemRead]:
        items, total = await service.list_by_owner(
            db,
            owner_id=current_user.id,
            skip=skip,
            limit=limit,
        )
        return PaginatedResponse[ItemRead](
            items=[ItemRead.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    @router.post("", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
    async def create_item(
        payload: ItemCreate,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> ItemRead:
        item = await service.create(db, payload, owner_id=current_user.id)
        return ItemRead.model_validate(item)

    @router.get("/{item_id}", response_model=ItemRead)
    async def get_item(
        item_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> ItemRead:
        item = await service.get(db, item_id)
        _assert_owner_or_superuser(item.owner_id, current_user)
        return ItemRead.model_validate(item)

    @router.patch("/{item_id}", response_model=ItemRead)
    async def update_item(
        item_id: int,
        payload: ItemUpdate,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> ItemRead:
        item = await service.get(db, item_id)
        _assert_owner_or_superuser(item.owner_id, current_user)
        updated = await service.update(db, item_id, payload)
        return ItemRead.model_validate(updated)

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_item(
        item_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> None:
        item = await service.get(db, item_id)
        _assert_owner_or_superuser(item.owner_id, current_user)
        await service.delete(db, item_id)

    return router
