"""Pydantic schemas for the items feature brick."""

from datetime import datetime

from pydantic import Field

from hex_fastapi_core.core import BaseSchema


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
