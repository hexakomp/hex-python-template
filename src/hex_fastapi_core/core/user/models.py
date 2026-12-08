"""Abstract SQLAlchemy user model for host applications to subclass."""

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from hex_fastapi_core.common.database import Base, IDMixin, TimestampMixin


class BaseUser(IDMixin, TimestampMixin, Base):
    """Abstract base user model supporting both password and optional PIN auth.

    Host applications should subclass this model, define `__tablename__`
    (e.g. `"users"`), and add any application-specific columns.
    """

    __abstract__ = True

    user_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_pin: Mapped[str | None] = mapped_column(String(255), nullable=True, default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
