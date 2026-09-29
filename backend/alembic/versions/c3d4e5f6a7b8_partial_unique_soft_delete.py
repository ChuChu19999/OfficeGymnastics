"""partial unique indexes for soft-deleted rows

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-09-29
"""
from __future__ import annotations
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from core.config import get_database_schema

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    # Для уже развёрнутых БД со старыми unique без partial — заменить.
    # Идемпотентно: drop IF EXISTS, затем create partial unique.
    op.execute(
        sa.text(
            f'DROP INDEX IF EXISTS "{SCHEMA}".uq_notification_kinds_code_active'
        )
    )
    op.execute(
        sa.text(
            f'ALTER TABLE "{SCHEMA}".notification_kinds DROP CONSTRAINT IF EXISTS notification_kinds_code_key'
        )
    )
    op.create_index(
        "uq_notification_kinds_code_active",
        "notification_kinds",
        ["code"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.execute(
        sa.text(
            f'DROP INDEX IF EXISTS "{SCHEMA}".uq_notification_deliveries_slot_active'
        )
    )
    op.execute(
        sa.text(
            f'ALTER TABLE "{SCHEMA}".notification_deliveries '
            f"DROP CONSTRAINT IF EXISTS uq_notification_deliveries_slot"
        )
    )
    op.create_index(
        "uq_notification_deliveries_slot_active",
        "notification_deliveries",
        ["kind_id", "username", "hostname", "slot_at"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_notification_deliveries_slot_active",
        table_name="notification_deliveries",
        schema=SCHEMA,
    )
    op.create_unique_constraint(
        "uq_notification_deliveries_slot",
        "notification_deliveries",
        ["kind_id", "username", "hostname", "slot_at"],
        schema=SCHEMA,
    )
    op.drop_index(
        "uq_notification_kinds_code_active",
        table_name="notification_kinds",
        schema=SCHEMA,
    )
    op.create_unique_constraint(
        "notification_kinds_code_key",
        "notification_kinds",
        ["code"],
        schema=SCHEMA,
    )
