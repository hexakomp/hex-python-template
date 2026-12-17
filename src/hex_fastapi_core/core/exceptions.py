"""Domain exceptions and FastAPI exception handler registration."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class LibraryError(Exception):
    """Base domain exception for hex_fastapi_core."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    detail: str = "Application error"

    def __init__(self, detail: str | None = None) -> None:
        if detail is not None:
            self.detail = detail
        super().__init__(self.detail)


class NotFoundError(LibraryError):
    """Raised when a requested resource does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    detail = "Resource not found"


class AlreadyExistsError(LibraryError):
    """Raised when creating/updating a resource violates uniqueness."""

    status_code = status.HTTP_409_CONFLICT
    detail = "Resource already exists"


class UnauthorizedError(LibraryError):
    """Raised when authentication fails or credentials are invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Could not validate credentials"


class ForbiddenError(LibraryError):
    """Raised when an authenticated user lacks required permissions."""

    status_code = status.HTTP_403_FORBIDDEN
    detail = "Not enough permissions"


class ValidationError(LibraryError):
    """Raised when domain-level validation fails."""

    status_code = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)
    detail = "Validation error"


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain exception handlers on the host FastAPI application."""

    @app.exception_handler(LibraryError)
    async def _library_error_handler(_request: Request, exc: LibraryError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, UnauthorizedError) else None
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=headers,
        )
