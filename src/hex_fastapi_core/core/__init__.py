"""Domain-agnostic core utilities, base classes, config, and CRUD abstractions."""

from hex_fastapi_core.core.config import LibraryConfig
from hex_fastapi_core.core.crud import BaseCRUDService
from hex_fastapi_core.core.database import Base, IDMixin, TimestampMixin
from hex_fastapi_core.core.dependencies import get_db
from hex_fastapi_core.core.exceptions import (
    AlreadyExistsError,
    ForbiddenError,
    LibraryError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
    register_exception_handlers,
)
from hex_fastapi_core.core.schemas import BaseSchema, PaginatedResponse

__all__ = [
    "AlreadyExistsError",
    "Base",
    "BaseCRUDService",
    "BaseSchema",
    "ForbiddenError",
    "IDMixin",
    "LibraryConfig",
    "LibraryError",
    "NotFoundError",
    "PaginatedResponse",
    "TimestampMixin",
    "UnauthorizedError",
    "ValidationError",
    "get_db",
    "register_exception_handlers",
]
