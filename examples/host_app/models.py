"""Host application SQLAlchemy models subclassing hex_fastapi_core."""

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from hex_fastapi_core.common import Base, IDMixin, TimestampMixin
from hex_fastapi_core.core.user import BaseUser


class AppUser(BaseUser):
    """Concrete User table adding a custom `full_name` column."""

    __tablename__ = "users"

    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)


class AbstractItem(IDMixin, TimestampMixin, Base):
    """Example abstract feature model using @declared_attr for extensible FK."""

    __abstract__ = True

    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    @declared_attr
    def owner_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)


class Item(AbstractItem):
    """Concrete Item table adding a custom `priority` column."""

    __tablename__ = "items"

    priority: Mapped[int] = mapped_column(default=1, nullable=False)
