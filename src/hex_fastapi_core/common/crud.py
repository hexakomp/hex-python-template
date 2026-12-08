"""Generic, stateless, overridable async CRUD service."""

from typing import Any, Generic, TypeVar, cast

from pydantic import BaseModel
from sqlalchemy import Select, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core.common.database import Base
from hex_fastapi_core.common.exceptions import AlreadyExistsError, NotFoundError, ValidationError

ModelT = TypeVar("ModelT", bound=Base)
CreateSchemaT = TypeVar("CreateSchemaT", bound=BaseModel)
UpdateSchemaT = TypeVar("UpdateSchemaT", bound=BaseModel)


class BaseCRUDService(Generic[ModelT, CreateSchemaT, UpdateSchemaT]):
    """Stateless async CRUD service for SQLAlchemy 2.0 models.

    Subclasses can override `_base_select`, `_apply_filters`,
    `_prepare_create_data`, and `_prepare_update_data` without rewriting
    pagination, commit/flush handling, or error mapping.
    """

    def __init__(self, model: type[ModelT], *, max_page_size: int = 200) -> None:
        self.model = model
        self.max_page_size = max_page_size

    def _primary_key_column(self) -> Any:
        mapper = inspect(self.model)
        return mapper.primary_key[0]

    def _base_select(self) -> Select[tuple[ModelT]]:
        """Base SELECT statement; override to add default filters or joins."""
        return select(self.model)

    def _apply_filters(
        self,
        stmt: Select[tuple[ModelT]],
        **filters: Any,
    ) -> Select[tuple[ModelT]]:
        """Apply simple equality filters for non-None keyword arguments."""
        for field, value in filters.items():
            if not hasattr(self.model, field):
                raise ValueError(f"Invalid filter field '{field}' for {self.model.__name__}")
            if value is not None:
                stmt = stmt.where(getattr(self.model, field) == value)
        return stmt

    def _prepare_create_data(
        self,
        obj_in: CreateSchemaT,
        **extra_fields: Any,
    ) -> dict[str, Any]:
        """Convert create schema + extra fields into model constructor kwargs."""
        data = obj_in.model_dump()
        data.update(extra_fields)
        return data

    def _prepare_update_data(
        self,
        obj_in: UpdateSchemaT,
        **extra_fields: Any,
    ) -> dict[str, Any]:
        """Convert update schema (unset fields excluded) + extra fields into kwargs."""
        data = obj_in.model_dump(exclude_unset=True)
        data.update(extra_fields)
        return data

    async def _persist(
        self,
        db: AsyncSession,
        instance: ModelT,
        *,
        commit: bool,
    ) -> ModelT:
        try:
            if commit:
                await db.commit()
            else:
                await db.flush()
        except IntegrityError as exc:
            await db.rollback()
            raise AlreadyExistsError(
                f"{self.model.__name__} violates a uniqueness or integrity constraint"
            ) from exc
        await db.refresh(instance)
        return instance

    async def get_optional(self, db: AsyncSession, id: Any) -> ModelT | None:
        """Fetch a single record by primary key, returning None if not found."""
        pk_col = self._primary_key_column()
        stmt = self._base_select().where(pk_col == id)
        result = await db.execute(stmt)
        return cast(ModelT | None, result.scalar_one_or_none())

    async def get(self, db: AsyncSession, id: Any) -> ModelT:
        """Fetch a single record by primary key or raise NotFoundError."""
        instance = await self.get_optional(db, id)
        if instance is None:
            raise NotFoundError(f"{self.model.__name__} with id={id} not found")
        return instance

    async def list(
        self,
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        **filters: Any,
    ) -> tuple[list[ModelT], int]:
        """Return a paginated list of records and the total matching count."""
        if skip < 0:
            raise ValidationError("skip must be >= 0")
        if limit < 1:
            raise ValidationError("limit must be >= 1")
        effective_limit = min(limit, self.max_page_size)

        filtered_stmt = self._apply_filters(self._base_select(), **filters)
        count_stmt = select(func.count()).select_from(filtered_stmt.subquery())
        total = int((await db.execute(count_stmt)).scalar_one())

        if not filtered_stmt._order_by_clauses:
            filtered_stmt = filtered_stmt.order_by(self._primary_key_column().asc())

        items_stmt = filtered_stmt.offset(skip).limit(effective_limit)
        items = cast(list[ModelT], list((await db.execute(items_stmt)).scalars().all()))
        return items, total

    async def create(
        self,
        db: AsyncSession,
        obj_in: CreateSchemaT,
        *,
        commit: bool = True,
        **extra_fields: Any,
    ) -> ModelT:
        """Create and persist a new record."""
        data = self._prepare_create_data(obj_in, **extra_fields)
        instance = self.model(**data)
        db.add(instance)
        return await self._persist(db, instance, commit=commit)

    async def update(
        self,
        db: AsyncSession,
        id: Any,
        obj_in: UpdateSchemaT,
        *,
        commit: bool = True,
        **extra_fields: Any,
    ) -> ModelT:
        """Partially update an existing record by primary key."""
        instance = await self.get(db, id)
        update_data = self._prepare_update_data(obj_in, **extra_fields)
        for field, value in update_data.items():
            setattr(instance, field, value)
        return await self._persist(db, instance, commit=commit)

    async def delete(
        self,
        db: AsyncSession,
        id: Any,
        *,
        commit: bool = True,
    ) -> None:
        """Delete an existing record by primary key."""
        instance = await self.get(db, id)
        await db.delete(instance)
        try:
            if commit:
                await db.commit()
            else:
                await db.flush()
        except IntegrityError as exc:
            await db.rollback()
            raise ValidationError(
                f"Cannot delete {self.model.__name__} with id={id}: referenced by other records"
            ) from exc
