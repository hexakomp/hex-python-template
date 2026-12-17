"""Authentication dependency factories for FastAPI host apps."""

from collections.abc import AsyncGenerator, Callable
from typing import TYPE_CHECKING, Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core.core.exceptions import ForbiddenError, UnauthorizedError
from hex_fastapi_core.features.auth.config import AuthConfig
from hex_fastapi_core.features.auth.security import decode_access_token

if TYPE_CHECKING:
    from hex_fastapi_core.features.user.service import UserService

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user() -> Any:
    """Placeholder current-user dependency.

    Host applications should build a concrete dependency via
    `build_get_current_user(auth_config, get_db, user_service)`.
    """
    raise NotImplementedError(
        "Host application must provide `get_current_user` (e.g. via build_get_current_user)."
    )


def build_get_current_user(
    *,
    auth_config: AuthConfig,
    get_db: Callable[[], AsyncGenerator[AsyncSession, None]],
    user_service: "UserService[Any, Any, Any]",
) -> Callable[..., Any]:
    """Create a FastAPI dependency that resolves the current active user from a Bearer JWT."""

    async def _get_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
        db: AsyncSession = Depends(get_db),
    ) -> Any:
        if credentials is None or not credentials.credentials:
            raise UnauthorizedError("Missing bearer token")

        payload = decode_access_token(credentials.credentials, auth_config)
        subject = str(payload["sub"])
        user = await user_service.get_by_user_id(db, subject)
        if user is None:
            raise UnauthorizedError("User no longer exists")
        if not user.is_active:
            raise UnauthorizedError("User account is inactive")
        if payload.get("token_version") != user.token_version:
            raise UnauthorizedError("Token has been revoked")
        return user

    return _get_current_user


def build_get_current_superuser(
    get_current_user: Callable[..., Any],
) -> Callable[..., Any]:
    """Create a FastAPI dependency that requires an authenticated superuser."""

    async def _get_current_superuser(
        current_user: Any = Depends(get_current_user),
    ) -> Any:
        if not getattr(current_user, "is_superuser", False):
            raise ForbiddenError("Superuser privileges required")
        return current_user

    return _get_current_superuser
