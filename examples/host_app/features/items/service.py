"""Item service extending BaseCRUDService."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from examples.host_app.features.items.models import Item
from examples.host_app.features.items.schemas import ItemCreate, ItemUpdate
from hex_fastapi_core.core import BaseCRUDService, ValidationError


class ItemService(BaseCRUDService[Item, ItemCreate, ItemUpdate]):
    """Custom item service adding domain validation and owner-scoped listing."""

    async def create(
        self,
        db: AsyncSession,
        obj_in: ItemCreate,
        *,
        commit: bool = True,
        **extra_fields: Any,
    ) -> Item:
        if "forbidden" in obj_in.title.lower():
            raise ValidationError("Item title cannot contain 'forbidden'")
        return await super().create(db, obj_in, commit=commit, **extra_fields)

    async def list_by_owner(
        self,
        db: AsyncSession,
        owner_id: int,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Item], int]:
        return await self.list(db, skip=skip, limit=limit, owner_id=owner_id)
