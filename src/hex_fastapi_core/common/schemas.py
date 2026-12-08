"""Shared Pydantic base schemas and generic pagination wrappers."""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class BaseSchema(BaseModel):
    """Base Pydantic schema configured for SQLAlchemy ORM attribute reading."""

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseSchema, Generic[T]):
    """Generic paginated list response."""

    items: list[T]
    total: int
    skip: int
    limit: int
