"""Authentication module."""

from hex_fastapi_core.features.auth.config import AuthConfig
from hex_fastapi_core.features.auth.dependencies import (
    build_get_current_superuser,
    build_get_current_user,
    get_current_user,
)
from hex_fastapi_core.features.auth.router import build_auth_router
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
    decode_access_token,
    decode_refresh_token,
    hash_secret,
    hash_secret_async,
    verify_secret,
    verify_secret_async,
    verify_secret_or_dummy_async,
)

__all__ = [
    "AuthConfig",
    "PasswordLoginRequest",
    "PinLoginRequest",
    "RefreshTokenRequest",
    "SignUpResponse",
    "Token",
    "build_auth_router",
    "build_get_current_superuser",
    "build_get_current_user",
    "create_access_token",
    "create_refresh_token",
    "decode_access_token",
    "decode_refresh_token",
    "get_current_user",
    "hash_secret",
    "hash_secret_async",
    "verify_secret",
    "verify_secret_async",
    "verify_secret_or_dummy_async",
]
