"""Pydantic schemas for User CRUD operations."""

from datetime import datetime

from pydantic import Field, field_validator

from hex_fastapi_core.common.schemas import BaseSchema


class UserBase(BaseSchema):
    """Shared user attributes."""

    user_id: str = Field(..., min_length=1, max_length=100)
    is_active: bool = True
    is_superuser: bool = False

    @field_validator("user_id")
    @classmethod
    def _validate_user_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("user_id must not be blank")
        return stripped


class UserCreate(UserBase):
    """Schema for creating a new user with password and optional PIN."""

    password: str = Field(..., min_length=6, max_length=1024)
    pin: str | None = Field(default=None, min_length=4, max_length=12)


class UserUpdate(BaseSchema):
    """Schema for partially updating an existing user."""

    password: str | None = Field(default=None, min_length=6, max_length=1024)
    pin: str | None = Field(default=None, min_length=4, max_length=12)
    is_active: bool | None = None
    is_superuser: bool | None = None


class UserRead(UserBase):
    """Public user representation (never exposes password or PIN hashes)."""

    id: int
    created_at: datetime
    updated_at: datetime
