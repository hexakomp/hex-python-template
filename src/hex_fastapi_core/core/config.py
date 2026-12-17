"""Core configuration models for hex_fastapi_core.

Configuration is injected explicitly by the host application; this module
never reads `.env` files or environment variables at import time.
"""

from pydantic import BaseModel, Field, model_validator


class LibraryConfig(BaseModel):
    """Top-level optional configuration container for core pagination defaults."""

    default_page_size: int = Field(default=50, ge=1, le=500)
    max_page_size: int = Field(default=200, ge=1, le=1000)

    @model_validator(mode="after")
    def _validate_page_sizes(self) -> "LibraryConfig":
        if self.default_page_size > self.max_page_size:
            raise ValueError("default_page_size cannot exceed max_page_size")
        return self
