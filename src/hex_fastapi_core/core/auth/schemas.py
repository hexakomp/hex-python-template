"""Authentication request and response schemas."""

from typing import Generic, TypeVar

from pydantic import Field, field_validator

from hex_fastapi_core.common.schemas import BaseSchema

UserReadT = TypeVar("UserReadT")


def _strip_non_blank_user_id(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("user_id must not be blank")
    return stripped


class Token(BaseSchema):
    """JWT access and refresh token response schema."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    auth_method: str = "password"


class RefreshTokenRequest(BaseSchema):
    """Request body for exchanging a refresh token for a new token pair."""

    refresh_token: str = Field(..., min_length=1)


class PasswordLoginRequest(BaseSchema):
    """Login request using user_id + password."""

    user_id: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=1024)

    _validate_user_id = field_validator("user_id")(_strip_non_blank_user_id)


class PinLoginRequest(BaseSchema):
    """Login request using user_id + PIN."""

    user_id: str = Field(..., min_length=1, max_length=100)
    pin: str = Field(..., min_length=4, max_length=12)

    _validate_user_id = field_validator("user_id")(_strip_non_blank_user_id)


class SignUpResponse(BaseSchema, Generic[UserReadT]):
    """Response schema for user sign-up containing the created user and token pair."""

    user: UserReadT
    token: Token
