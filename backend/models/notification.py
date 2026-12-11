from __future__ import annotations
from datetime import datetime, time
import enum
from typing import Any
from uuid import UUID
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship
from core.config import get_database_schema
from models.base import BaseModel


class ScheduleMode(enum.StrEnum):
    FIXED_TIMES = "fixed_times"
    INTERVAL = "interval"


class ExclusionMode(enum.StrEnum):
    """Как список исключений влияет на рассылку уведомления."""

    EXCLUDE = "exclude"
    INCLUDE_ONLY = "include_only"


class NotificationFile(BaseModel):
    """Файл уведомления (изображение и т.п.), отдельно от содержимого."""

    __tablename__ = "notification_files"

    # Байты не грузятся при обычном SELECT, только при явном обращении / undefer.
    content: Mapped[bytes] = deferred(mapped_column(LargeBinary, nullable=False))
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    payloads: Mapped[list[NotificationPayload]] = relationship(back_populates="file")


class NotificationPayload(BaseModel):
    """Конкретное уведомление (заголовок, текст, опционально вложение)."""

    __tablename__ = "notification_payloads"
    __table_args__ = (
        CheckConstraint(
            "exclusion_mode IN ('exclude', 'include_only')",
            name="ck_notification_payloads_exclusion_mode",
        ),
        {"schema": get_database_schema()},
    )

    file_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(f"{get_database_schema()}.notification_files.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # exclude — не слать совпавшим; include_only — слать только совпавшим.
    exclusion_mode: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ExclusionMode.EXCLUDE.value,
        server_default=ExclusionMode.EXCLUDE.value,
    )

    file: Mapped[NotificationFile | None] = relationship(back_populates="payloads")
    schedules: Mapped[list[NotificationSchedule]] = relationship(back_populates="payload")
    exclusions: Mapped[list[NotificationExclusion]] = relationship(back_populates="payload")


class NotificationSchedule(BaseModel):
    """Расписание доставки для конкретного уведомления."""

    __tablename__ = "notification_schedules"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('fixed_times', 'interval')",
            name="ck_notification_schedules_mode",
        ),
        {"schema": get_database_schema()},
    )

    payload_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{get_database_schema()}.notification_payloads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    fixed_times: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    interval_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    workdays_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    work_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    work_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    payload: Mapped[NotificationPayload] = relationship(back_populates="schedules")


class NotificationExclusion(BaseModel):
    """Запись списка: кого исключить или кому слать (режим на payload), пустое поле = «любой»."""

    __tablename__ = "notification_exclusions"

    payload_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(f"{get_database_schema()}.notification_payloads.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hostname: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    payload: Mapped[NotificationPayload | None] = relationship(back_populates="exclusions")


class NotificationDelivery(BaseModel):
    """Журнал доставки: один event_key на пользователя/хост/уведомление."""

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        Index(
            "uq_notification_deliveries_event_active",
            "payload_id",
            "username",
            "hostname",
            "event_key",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"schema": get_database_schema()},
    )

    payload_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{get_database_schema()}.notification_payloads.id", ondelete="CASCADE"),
        nullable=False,
    )
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    event_key: Mapped[str] = mapped_column(String(128), nullable=False)
    slot_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    delivered_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    acked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    priority: Mapped[str] = mapped_column(String(32), nullable=False, default="normal")

    payload: Mapped[NotificationPayload] = relationship()


class AgentRegistration(BaseModel):
    """Онлайн-агент: callback для server-push webhook."""

    __tablename__ = "agent_registrations"
    __table_args__ = (
        Index(
            "uq_agent_registrations_host_user_active",
            "username",
            "hostname",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"schema": get_database_schema()},
    )

    username: Mapped[str] = mapped_column(String(255), nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    callback_base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    # Ручная блокировка из UI.
    is_disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
