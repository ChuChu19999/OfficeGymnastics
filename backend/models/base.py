from __future__ import annotations
from datetime import datetime
from typing import Any, ClassVar
from uuid import UUID, uuid4
import pendulum
from sqlalchemy import DateTime, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from core.config import get_database_schema
from core.database import Base


class BaseModel(Base):
    __abstract__ = True
    __table_args__: ClassVar[Any] = {"schema": get_database_schema()}

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    def soft_delete(self) -> None:
        """Мягко удалить запись."""
        self.deleted_at = pendulum.now().naive()
