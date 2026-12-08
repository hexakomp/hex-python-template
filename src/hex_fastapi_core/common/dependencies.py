"""Abstract placeholder dependencies to be overridden or injected by the host app."""

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Placeholder async DB session dependency.

    Host applications must provide their own `get_db` dependency yielding an
    `AsyncSession` into router factories or via `app.dependency_overrides`.
    """
    raise NotImplementedError(
        "Host application must provide a `get_db` dependency returning AsyncSession."
    )
    yield  # pragma: no cover


async def get_current_user() -> Any:
    """Placeholder current-user dependency.

    Host applications should build a concrete dependency via
    `build_get_current_user(auth_config, get_db, user_service)`.
    """
    raise NotImplementedError(
        "Host application must provide `get_current_user` (e.g. via build_get_current_user)."
    )
