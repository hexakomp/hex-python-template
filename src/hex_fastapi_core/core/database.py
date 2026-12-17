"""SQLAlchemy 2.0 async declarative base and reusable column mixins."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Base(AsyncAttrs, DeclarativeBase):
    """Shared declarative base for all library and host-app models.

    Host apps should inherit from this `Base` (directly or via library abstract
    models) and pass `Base.metadata` to Alembic's `target_metadata`.
    """


class IDMixin:
    """Integer primary-key mixin."""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)


class TimestampMixin:
    """UTC created_at / updated_at timestamp mixin."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )
