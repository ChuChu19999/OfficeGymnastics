"""initial notification service schema

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-09-29
"""
from __future__ import annotations
from typing import Sequence, Union
import uuid
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from core.config import get_database_schema

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = get_database_schema()

KIND_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
PAYLOAD_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
SCHEDULE_ID = uuid.UUID("33333333-3333-3333-3333-333333333333")


def upgrade() -> None:
    op.execute(sa.text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
    op.create_table(
        "notification_kinds",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        "uq_notification_kinds_code_active",
        "notification_kinds",
        ["code"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "notification_payloads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("kind_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("image_data", sa.LargeBinary(), nullable=True),
        sa.Column("image_content_type", sa.String(length=128), nullable=True),
        sa.Column("image_checksum", sa.String(length=64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("valid_from", sa.DateTime(), nullable=True),
        sa.Column("valid_to", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["kind_id"], [f"{SCHEMA}.notification_kinds.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_notification_payloads_kind_id",
        "notification_payloads",
        ["kind_id"],
        schema=SCHEMA,
    )
    op.create_table(
        "notification_schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("kind_id", sa.Uuid(), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("fixed_times", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("interval_minutes", sa.Integer(), nullable=True),
        sa.Column("workdays_only", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("work_start", sa.Time(), nullable=True),
        sa.Column("work_end", sa.Time(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.CheckConstraint("mode IN ('fixed_times', 'interval')", name="ck_notification_schedules_mode"),
        sa.ForeignKeyConstraint(["kind_id"], [f"{SCHEMA}.notification_kinds.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_notification_schedules_kind_id",
        "notification_schedules",
        ["kind_id"],
        schema=SCHEMA,
    )
    op.create_table(
        "notification_exclusions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("kind_id", sa.Uuid(), nullable=True),
        sa.Column("username", sa.String(length=255), nullable=True),
        sa.Column("hostname", sa.String(length=255), nullable=True),
        sa.Column("date_from", sa.Date(), nullable=True),
        sa.Column("date_to", sa.Date(), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.ForeignKeyConstraint(["kind_id"], [f"{SCHEMA}.notification_kinds.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_notification_exclusions_kind_id",
        "notification_exclusions",
        ["kind_id"],
        schema=SCHEMA,
    )
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("kind_id", sa.Uuid(), nullable=False),
        sa.Column("payload_id", sa.Uuid(), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("hostname", sa.String(length=255), nullable=False),
        sa.Column("slot_at", sa.DateTime(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["kind_id"], [f"{SCHEMA}.notification_kinds.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payload_id"], [f"{SCHEMA}.notification_payloads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        "uq_notification_deliveries_slot_active",
        "notification_deliveries",
        ["kind_id", "username", "hostname", "slot_at"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_notification_deliveries_kind_id",
        "notification_deliveries",
        ["kind_id"],
        schema=SCHEMA,
    )

    op.execute(
        sa.text(
            f"""
            INSERT INTO "{SCHEMA}".notification_kinds (id, code, name, description, is_active)
            VALUES (
                :id,
                'office_gymnastics',
                'Производственная гимнастика',
                'Напоминания о производственной гимнастике на рабочих местах',
                true
            )
            """
        ).bindparams(id=KIND_ID)
    )
    op.execute(
        sa.text(
            f"""
            INSERT INTO "{SCHEMA}".notification_payloads (id, kind_id, title, body, is_active)
            VALUES (
                :id,
                :kind_id,
                'Производственная гимнастика',
                'Пора сделать производственную гимнастику!',
                true
            )
            """
        ).bindparams(id=PAYLOAD_ID, kind_id=KIND_ID)
    )
    op.execute(
        sa.text(
            f"""
            INSERT INTO "{SCHEMA}".notification_schedules (
                id, kind_id, mode, fixed_times, interval_minutes,
                workdays_only, work_start, work_end, is_active
            )
            VALUES (
                :id,
                :kind_id,
                'fixed_times',
                '["10:00", "12:30", "15:00", "17:00"]'::jsonb,
                NULL,
                true,
                '09:00',
                '18:00',
                true
            )
            """
        ).bindparams(id=SCHEDULE_ID, kind_id=KIND_ID)
    )


def downgrade() -> None:
    op.drop_table("notification_deliveries", schema=SCHEMA)
    op.drop_table("notification_exclusions", schema=SCHEMA)
    op.drop_table("notification_schedules", schema=SCHEMA)
    op.drop_table("notification_payloads", schema=SCHEMA)
    op.drop_table("notification_kinds", schema=SCHEMA)
