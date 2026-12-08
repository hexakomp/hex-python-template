"""Host application Pydantic schemas extending core user and item schemas."""

from datetime import datetime

from pydantic import Field

from hex_fastapi_core.common import BaseSchema
from hex_fastapi_core.core.user import UserCreate, UserRead, UserUpdate


class AppUserCreate(UserCreate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserUpdate(UserUpdate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserRead(UserRead):
    full_name: str | None = None


class ItemCreate(BaseSchema):
    title: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    priority: int = Field(default=1, ge=1, le=5)


class ItemUpdate(BaseSchema):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    priority: int | None = Field(default=None, ge=1, le=5)


class ItemRead(BaseSchema):
    id: int
    title: str
    description: str | None
    priority: int
    owner_id: int
    created_at: datetime
    updated_at: datetime
