"""Pydantic schemas extending hex_fastapi_core.features.user schemas."""

from pydantic import Field

from hex_fastapi_core.features.user import UserCreate, UserRead, UserUpdate


class AppUserCreate(UserCreate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserUpdate(UserUpdate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserRead(UserRead):
    full_name: str | None = None
