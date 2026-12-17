"""Password/PIN hashing and JWT token creation & verification helpers."""

import asyncio
import functools
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from hex_fastapi_core.core.exceptions import UnauthorizedError
from hex_fastapi_core.features.auth.config import AuthConfig

_password_hasher = PasswordHash.recommended()


@functools.lru_cache(maxsize=1)
def _get_dummy_hash() -> str:
    """Lazily compute a dummy hash so module import does not run Argon2."""
    return _password_hasher.hash("dummy-timing-equalization-secret")


def hash_secret(secret: str) -> str:
    """Hash a password or PIN using Argon2."""
    return _password_hasher.hash(secret)


def verify_secret(plain_secret: str, hashed_secret: str) -> bool:
    """Verify a plain password or PIN against its stored hash."""
    return _password_hasher.verify(plain_secret, hashed_secret)


async def hash_secret_async(secret: str) -> str:
    """Hash a password or PIN in a worker thread to avoid blocking the event loop."""
    return await asyncio.to_thread(hash_secret, secret)


async def verify_secret_async(plain_secret: str, hashed_secret: str) -> bool:
    """Verify a password or PIN in a worker thread to avoid blocking the event loop."""
    return await asyncio.to_thread(verify_secret, plain_secret, hashed_secret)


async def verify_secret_or_dummy_async(plain_secret: str, hashed_secret: str | None) -> bool:
    """Verify a secret off the event loop, using a dummy hash if missing."""
    if hashed_secret is None:
        dummy_hash = await asyncio.to_thread(_get_dummy_hash)
        await verify_secret_async(plain_secret, dummy_hash)
        return False
    return await verify_secret_async(plain_secret, hashed_secret)


def _verification_key(auth_config: AuthConfig) -> str:
    if auth_config.algorithm.startswith(("RS", "ES")) and auth_config.public_key:
        return auth_config.public_key
    return auth_config.secret_key


def _create_token(
    subject: str,
    auth_config: AuthConfig,
    *,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT with the given type and lifetime."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = dict(extra_claims) if extra_claims else {}
    payload.update(
        {
            "sub": subject,
            "iat": now,
            "exp": now + expires_delta,
            "jti": uuid.uuid4().hex,
            "token_type": token_type,
        }
    )
    return jwt.encode(payload, auth_config.secret_key, algorithm=auth_config.algorithm)


def _decode_token(token: str, auth_config: AuthConfig, *, expected_type: str) -> dict[str, Any]:
    """Decode a JWT and verify its subject and token_type claims."""
    try:
        payload = jwt.decode(
            token,
            _verification_key(auth_config),
            algorithms=[auth_config.algorithm],
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired token") from exc

    if not payload.get("sub"):
        raise UnauthorizedError("Token missing subject claim")

    token_type = payload.get("token_type")
    if token_type != expected_type:
        raise UnauthorizedError("Invalid token type")

    return dict(payload)


def create_access_token(
    subject: str,
    auth_config: AuthConfig,
    *,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token."""
    return _create_token(
        subject,
        auth_config,
        token_type="access",
        expires_delta=timedelta(minutes=auth_config.access_token_expire_minutes),
        extra_claims=extra_claims,
    )


def create_refresh_token(
    subject: str,
    auth_config: AuthConfig,
    *,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT refresh token."""
    return _create_token(
        subject,
        auth_config,
        token_type="refresh",
        expires_delta=timedelta(days=auth_config.refresh_token_expire_days),
        extra_claims=extra_claims,
    )


def decode_access_token(token: str, auth_config: AuthConfig) -> dict[str, Any]:
    """Decode and validate a JWT access token, raising UnauthorizedError on failure."""
    return _decode_token(token, auth_config, expected_type="access")


def decode_refresh_token(token: str, auth_config: AuthConfig) -> dict[str, Any]:
    """Decode and validate a JWT refresh token, raising UnauthorizedError on failure."""
    return _decode_token(token, auth_config, expected_type="refresh")
