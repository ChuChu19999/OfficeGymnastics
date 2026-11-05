"""Привязать расписание к payload вместо kind.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-11-03
"""

from __future__ import annotations
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
from core.config import get_database_schema

revision: str = "e5f6a7b8c9d0"
down_revision: str | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    op.add_column(
        "notification_schedules",
        sa.Column("payload_id", sa.Uuid(), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        sa.text(
            f"""
            UPDATE "{SCHEMA}".notification_schedules AS s
            SET payload_id = (
                SELECT p.id
                FROM "{SCHEMA}".notification_payloads AS p
                WHERE p.kind_id = s.kind_id
                  AND p.deleted_at IS NULL
                ORDER BY p.created_at ASC
                LIMIT 1
            )
            """
        )
    )
    op.execute(
        sa.text(
            f"""
            DELETE FROM "{SCHEMA}".notification_schedules
            WHERE payload_id IS NULL
            """
        )
    )
    op.alter_column(
        "notification_schedules",
        "payload_id",
        existing_type=sa.Uuid(),
        nullable=False,
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_notification_schedules_payload_id",
        "notification_schedules",
        "notification_payloads",
        ["payload_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_notification_schedules_payload_id",
        "notification_schedules",
        ["payload_id"],
        schema=SCHEMA,
    )
    op.drop_index("ix_notification_schedules_kind_id", table_name="notification_schedules", schema=SCHEMA)
    op.drop_constraint(
        "notification_schedules_kind_id_fkey",
        "notification_schedules",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("notification_schedules", "kind_id", schema=SCHEMA)


def downgrade() -> None:
    op.add_column(
        "notification_schedules",
        sa.Column("kind_id", sa.Uuid(), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        sa.text(
            f"""
            UPDATE "{SCHEMA}".notification_schedules AS s
            SET kind_id = (
                SELECT p.kind_id
                FROM "{SCHEMA}".notification_payloads AS p
                WHERE p.id = s.payload_id
            )
            """
        )
    )
    op.execute(
        sa.text(
            f"""
            DELETE FROM "{SCHEMA}".notification_schedules
            WHERE kind_id IS NULL
            """
        )
    )
    op.alter_column(
        "notification_schedules",
        "kind_id",
        existing_type=sa.Uuid(),
        nullable=False,
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "notification_schedules_kind_id_fkey",
        "notification_schedules",
        "notification_kinds",
        ["kind_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_notification_schedules_kind_id",
        "notification_schedules",
        ["kind_id"],
        schema=SCHEMA,
    )
    op.drop_index("ix_notification_schedules_payload_id", table_name="notification_schedules", schema=SCHEMA)
    op.drop_constraint(
        "fk_notification_schedules_payload_id",
        "notification_schedules",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("notification_schedules", "payload_id", schema=SCHEMA)
