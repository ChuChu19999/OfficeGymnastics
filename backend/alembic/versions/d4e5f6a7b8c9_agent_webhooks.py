"""agent registrations and webhook delivery fields

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-09-29
"""
from __future__ import annotations
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from core.config import get_database_schema

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    op.create_table(
        "agent_registrations",
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("hostname", sa.String(length=255), nullable=False),
        sa.Column("callback_base_url", sa.String(length=512), nullable=False),
        sa.Column("kinds", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=False), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=False), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=False), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        "uq_agent_registrations_host_user_active",
        "agent_registrations",
        ["username", "hostname"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.add_column(
        "notification_deliveries",
        sa.Column("event_key", sa.String(length=128), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_deliveries",
        sa.Column("acked_at", sa.DateTime(timezone=False), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_deliveries",
        sa.Column("priority", sa.String(length=32), nullable=False, server_default="normal"),
        schema=SCHEMA,
    )
    op.execute(
        sa.text(
            f"""
            UPDATE "{SCHEMA}".notification_deliveries
            SET event_key = 'slot:' || to_char(slot_at, 'YYYY-MM-DD"T"HH24:MI:SS'),
                acked_at = delivered_at
            WHERE event_key IS NULL
            """
        )
    )
    op.alter_column(
        "notification_deliveries",
        "event_key",
        existing_type=sa.String(length=128),
        nullable=False,
        schema=SCHEMA,
    )
    op.execute(
        sa.text(f'DROP INDEX IF EXISTS "{SCHEMA}".uq_notification_deliveries_slot_active')
    )
    op.create_index(
        "uq_notification_deliveries_event_active",
        "notification_deliveries",
        ["kind_id", "username", "hostname", "event_key"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.execute(
        sa.text(f'DROP INDEX IF EXISTS "{SCHEMA}".uq_notification_deliveries_event_active')
    )
    op.create_index(
        "uq_notification_deliveries_slot_active",
        "notification_deliveries",
        ["kind_id", "username", "hostname", "slot_at"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_column("notification_deliveries", "priority", schema=SCHEMA)
    op.drop_column("notification_deliveries", "acked_at", schema=SCHEMA)
    op.drop_column("notification_deliveries", "event_key", schema=SCHEMA)
    op.execute(
        sa.text(f'DROP INDEX IF EXISTS "{SCHEMA}".uq_agent_registrations_host_user_active')
    )
    op.drop_table("agent_registrations", schema=SCHEMA)
