"""Customizable router factory for User CRUD endpoints."""

from collections.abc import AsyncGenerator, Callable
from enum import Enum
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core.core.exceptions import ForbiddenError
from hex_fastapi_core.core.schemas import BaseSchema, PaginatedResponse
from hex_fastapi_core.features.auth.dependencies import build_get_current_superuser
from hex_fastapi_core.features.user.schemas import UserCreate, UserRead, UserUpdate
from hex_fastapi_core.features.user.service import UserService


def _assert_self_or_superuser(current_user: Any, target_user_id: Any) -> None:
    if not getattr(current_user, "is_superuser", False) and current_user.id != target_user_id:
        raise ForbiddenError("Not enough permissions to access this user")


def build_user_router(
    *,
    service: UserService[Any, Any, Any],
    get_db: Callable[[], AsyncGenerator[AsyncSession, None]],
    get_current_user: Callable[..., Any] | None = None,
    create_schema: type[BaseSchema] = UserCreate,
    update_schema: type[BaseSchema] = UserUpdate,
    read_schema: type[BaseSchema] = UserRead,
    id_type: type[Any] = int,
    prefix: str = "/users",
    tags: list[str | Enum] | None = None,
    allow_public_registration: bool = True,
    require_auth: bool = True,
    default_page_size: int = 50,
    max_page_size: int = 200,
) -> APIRouter:
    """Build a customizable APIRouter for User CRUD operations.

    Binds `create_schema`, `update_schema`, and `read_schema` directly onto
    endpoint `__annotations__` so FastAPI validates and documents subclassed
    host-app schemas accurately.
    """
    if require_auth and get_current_user is None:
        raise ValueError(
            "get_current_user is required unless require_auth=False is explicitly set"
        )
    if default_page_size < 1 or max_page_size < 1 or default_page_size > max_page_size:
        raise ValueError("Invalid pagination bounds: 1 <= default_page_size <= max_page_size")
    router = APIRouter(prefix=prefix, tags=tags or ["users"])
    superuser_dep = (
        build_get_current_superuser(get_current_user) if get_current_user is not None else None
    )
    superuser_deps = [Depends(superuser_dep)] if superuser_dep is not None else []
    create_deps = [] if allow_public_registration else superuser_deps
    paginated_model = PaginatedResponse[read_schema]  # type: ignore[valid-type]

    async def list_users(
        skip: int = Query(default=0, ge=0),
        limit: int = Query(default=default_page_size, ge=1, le=max_page_size),
        db: AsyncSession = Depends(get_db),
    ) -> Any:
        items, total = await service.list(db, skip=skip, limit=limit)
        return paginated_model(
            items=[read_schema.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    list_users.__annotations__["return"] = paginated_model
    router.get("", response_model=paginated_model, dependencies=superuser_deps)(list_users)

    if get_current_user is not None:

        async def read_me(current_user: Any = Depends(get_current_user)) -> Any:
            return read_schema.model_validate(current_user)

        read_me.__annotations__["return"] = read_schema
        router.get("/me", response_model=read_schema)(read_me)

    async def create_user(
        payload: Any,
        db: AsyncSession = Depends(get_db),
    ) -> Any:
        extra: dict[str, Any] = {}
        if allow_public_registration:
            extra["is_superuser"] = False
            extra["is_active"] = True
        user = await service.create(db, payload, **extra)
        return read_schema.model_validate(user)

    create_user.__annotations__["payload"] = create_schema
    create_user.__annotations__["return"] = read_schema
    router.post(
        "",
        response_model=read_schema,
        status_code=status.HTTP_201_CREATED,
        dependencies=create_deps,
    )(create_user)

    async def _no_auth() -> None:
        return None

    active_user_dep = get_current_user if get_current_user is not None else _no_auth

    async def get_user(
        user_id: Any,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(active_user_dep),
    ) -> Any:
        if get_current_user is not None:
            _assert_self_or_superuser(current_user, user_id)
        user = await service.get(db, user_id)
        return read_schema.model_validate(user)

    get_user.__annotations__["user_id"] = id_type
    get_user.__annotations__["return"] = read_schema
    router.get("/{user_id}", response_model=read_schema)(get_user)

    async def update_user(
        user_id: Any,
        payload: Any,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(active_user_dep),
    ) -> Any:
        if get_current_user is not None:
            _assert_self_or_superuser(current_user, user_id)
            if not getattr(current_user, "is_superuser", False):
                restricted = {"is_superuser", "is_active"} & payload.model_fields_set
                if restricted:
                    raise ForbiddenError("Only superusers can modify active or superuser status")
        user = await service.update(db, user_id, payload)
        return read_schema.model_validate(user)

    update_user.__annotations__["user_id"] = id_type
    update_user.__annotations__["payload"] = update_schema
    update_user.__annotations__["return"] = read_schema
    router.patch("/{user_id}", response_model=read_schema)(update_user)

    async def delete_user(
        user_id: Any,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(active_user_dep),
    ) -> None:
        if get_current_user is not None:
            _assert_self_or_superuser(current_user, user_id)
        await service.delete(db, user_id)

    delete_user.__annotations__["user_id"] = id_type
    router.delete(
        "/{user_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )(delete_user)

    return router
