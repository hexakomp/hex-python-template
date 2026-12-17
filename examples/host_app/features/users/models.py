"""Concrete User SQLAlchemy model extending hex_fastapi_core.features.user.BaseUser."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from hex_fastapi_core.features.user import BaseUser


class AppUser(BaseUser):
    """Concrete User table adding a custom `full_name` column."""

    __tablename__ = "users"

    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
