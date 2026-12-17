"""Router factory for authentication endpoints (sign-up, password, PIN, and refresh token)."""

from collections.abc import AsyncGenerator, Callable, Sequence
from enum import Enum
from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core.core.exceptions import UnauthorizedError
from hex_fastapi_core.core.schemas import BaseSchema
from hex_fastapi_core.features.auth.config import AuthConfig
from hex_fastapi_core.features.auth.schemas import (
    PasswordLoginRequest,
    PinLoginRequest,
    RefreshTokenRequest,
    SignUpResponse,
    Token,
)
from hex_fastapi_core.features.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
)
from hex_fastapi_core.features.user.schemas import UserCreate, UserRead
from hex_fastapi_core.features.user.service import UserService

_UNAUTHORIZED_RESPONSE: dict[int | str, dict[str, Any]] = {
    401: {"description": "Invalid credentials or token"},
}
_CONFLICT_RESPONSE: dict[int | str, dict[str, Any]] = {
    409: {"description": "User already exists"},
}


def _issue_token_pair(
    *,
    subject: str,
    auth_config: AuthConfig,
    auth_method: str,
    token_version: int,
) -> Token:
    """Create a matching access + refresh token pair."""
    claims: dict[str, Any] = {
        "auth_method": auth_method,
        "token_version": token_version,
    }
    return Token(
        access_token=create_access_token(
            subject=subject,
            auth_config=auth_config,
            extra_claims=claims,
        ),
        refresh_token=create_refresh_token(
            subject=subject,
            auth_config=auth_config,
            extra_claims=claims,
        ),
        auth_method=auth_method,
    )


async def _resolve_refresh_user(
    *,
    refresh_token: str,
    auth_config: AuthConfig,
    db: AsyncSession,
    user_service: UserService[Any, Any, Any],
) -> tuple[Any, dict[str, Any]]:
    """Decode a refresh token and validate the corresponding active user and token_version."""
    claims = decode_refresh_token(refresh_token, auth_config)
    subject = str(claims["sub"])
    user = await user_service.get_by_user_id(db, subject)
    if user is None:
        raise UnauthorizedError("User no longer exists")
    if not user.is_active:
        raise UnauthorizedError("User account is inactive")
    if claims.get("token_version") != user.token_version:
        raise UnauthorizedError("Token has been revoked")
    return user, claims


def build_auth_router(
    *,
    auth_config: AuthConfig,
    get_db: Callable[[], AsyncGenerator[AsyncSession, None]],
    user_service: UserService[Any, Any, Any],
    prefix: str = "/auth",
    tags: Sequence[str | Enum] | None = None,
    dependencies: Sequence[Any] | None = None,
    create_schema: type[BaseSchema] = UserCreate,
    read_schema: type[BaseSchema] = UserRead,
    enable_signup: bool = True,
    enable_password_login: bool = True,
    enable_pin_login: bool = True,
    enable_refresh_token: bool = True,
    enable_logout: bool = True,
) -> APIRouter:
    """Build an APIRouter exposing sign-up, password/PIN login, refresh token, and logout."""
    if not (
        enable_signup
        or enable_password_login
        or enable_pin_login
        or enable_refresh_token
        or enable_logout
    ):
        raise ValueError("At least one auth endpoint must be enabled")

    router = APIRouter(
        prefix=prefix,
        tags=["auth"] if tags is None else list(tags),
        dependencies=list(dependencies) if dependencies else None,
    )

    if enable_signup:
        signup_response_model = SignUpResponse[read_schema]  # type: ignore[valid-type]

        async def signup(
            payload: Any,
            db: AsyncSession = Depends(get_db),
        ) -> Any:
            user = await user_service.create(
                db,
                payload,
                is_superuser=False,
                is_active=True,
            )
            token = _issue_token_pair(
                subject=user.user_id,
                auth_config=auth_config,
                auth_method="password",
                token_version=user.token_version,
            )
            return signup_response_model(
                user=read_schema.model_validate(user),
                token=token,
            )

        signup.__annotations__["payload"] = create_schema
        signup.__annotations__["return"] = signup_response_model
        router.post(
            "/signup",
            response_model=signup_response_model,
            status_code=status.HTTP_201_CREATED,
            responses=_CONFLICT_RESPONSE,
        )(signup)

    if enable_password_login:

        @router.post("/login", response_model=Token, responses=_UNAUTHORIZED_RESPONSE)
        async def login_with_password(
            payload: PasswordLoginRequest,
            db: AsyncSession = Depends(get_db),
        ) -> Token:
            user = await user_service.authenticate_password(
                db,
                user_id=payload.user_id,
                password=payload.password,
            )
            return _issue_token_pair(
                subject=user.user_id,
                auth_config=auth_config,
                auth_method="password",
                token_version=user.token_version,
            )

    if enable_pin_login:

        @router.post("/login/pin", response_model=Token, responses=_UNAUTHORIZED_RESPONSE)
        async def login_with_pin(
            payload: PinLoginRequest,
            db: AsyncSession = Depends(get_db),
        ) -> Token:
            user = await user_service.authenticate_pin(
                db,
                user_id=payload.user_id,
                pin=payload.pin,
            )
            return _issue_token_pair(
                subject=user.user_id,
                auth_config=auth_config,
                auth_method="pin",
                token_version=user.token_version,
            )

    if enable_refresh_token:

        @router.post("/refresh", response_model=Token, responses=_UNAUTHORIZED_RESPONSE)
        async def refresh_access_token(
            payload: RefreshTokenRequest,
            db: AsyncSession = Depends(get_db),
        ) -> Token:
            user, claims = await _resolve_refresh_user(
                refresh_token=payload.refresh_token,
                auth_config=auth_config,
                db=db,
                user_service=user_service,
            )
            auth_method = str(claims.get("auth_method") or "refresh")
            return _issue_token_pair(
                subject=user.user_id,
                auth_config=auth_config,
                auth_method=auth_method,
                token_version=user.token_version,
            )

    if enable_logout:

        @router.post(
            "/logout",
            status_code=status.HTTP_204_NO_CONTENT,
            responses=_UNAUTHORIZED_RESPONSE,
        )
        async def logout(
            payload: RefreshTokenRequest,
            db: AsyncSession = Depends(get_db),
        ) -> None:
            user, _ = await _resolve_refresh_user(
                refresh_token=payload.refresh_token,
                auth_config=auth_config,
                db=db,
                user_service=user_service,
            )
            await user_service.revoke_tokens(db, user)

    return router
