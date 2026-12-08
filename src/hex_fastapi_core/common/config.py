"""Configuration models for hex_fastapi_core.

Configuration is injected explicitly by the host application; this module
never reads `.env` files or environment variables at import time.
"""

from pydantic import BaseModel, Field, field_validator, model_validator

ALLOWED_JWT_ALGORITHMS = frozenset(
    {"HS256", "HS384", "HS512", "RS256", "RS384", "RS512", "ES256", "ES384", "ES512"}
)


class AuthConfig(BaseModel):
    """JWT and authentication configuration injected by the host application."""

    secret_key: str = Field(
        ...,
        min_length=32,
        description="Signing key (HMAC secret or PEM private key for RS*/ES*)",
    )
    public_key: str | None = Field(
        default=None,
        description="PEM public key for verifying asymmetric JWT algorithms (RS*/ES*)",
    )
    algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    access_token_expire_minutes: int = Field(
        default=30,
        ge=1,
        description="Access token lifetime in minutes",
    )
    refresh_token_expire_days: int = Field(
        default=30,
        ge=1,
        description="Refresh token lifetime in days",
    )

    @field_validator("algorithm")
    @classmethod
    def _validate_algorithm(cls, value: str) -> str:
        if value not in ALLOWED_JWT_ALGORITHMS:
            allowed = ", ".join(sorted(ALLOWED_JWT_ALGORITHMS))
            raise ValueError(f"Unsupported JWT algorithm '{value}'. Allowed: {allowed}")
        return value

    @model_validator(mode="after")
    def _validate_asymmetric_keys(self) -> "AuthConfig":
        if self.algorithm.startswith(("RS", "ES")) and not self.public_key:
            raise ValueError(
                f"public_key is required when using asymmetric algorithm '{self.algorithm}'"
            )
        return self


class LibraryConfig(BaseModel):
    """Top-level optional configuration container for the library."""

    auth: AuthConfig
    default_page_size: int = Field(default=50, ge=1, le=500)
    max_page_size: int = Field(default=200, ge=1, le=1000)

    @model_validator(mode="after")
    def _validate_page_sizes(self) -> "LibraryConfig":
        if self.default_page_size > self.max_page_size:
            raise ValueError("default_page_size cannot exceed max_page_size")
        return self
