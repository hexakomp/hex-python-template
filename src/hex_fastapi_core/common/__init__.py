"""Common utilities, base classes, config, and CRUD abstractions."""

from hex_fastapi_core.common.config import AuthConfig, LibraryConfig
from hex_fastapi_core.common.crud import BaseCRUDService
from hex_fastapi_core.common.database import Base, IDMixin, TimestampMixin
from hex_fastapi_core.common.dependencies import get_current_user, get_db
from hex_fastapi_core.common.exceptions import (
    AlreadyExistsError,
    ForbiddenError,
    LibraryError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
    register_exception_handlers,
)
from hex_fastapi_core.common.schemas import BaseSchema, PaginatedResponse

__all__ = [
    "AlreadyExistsError",
    "AuthConfig",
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
    "get_current_user",
    "get_db",
    "register_exception_handlers",
]
