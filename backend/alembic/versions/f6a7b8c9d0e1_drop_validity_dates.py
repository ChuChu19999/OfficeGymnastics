"""Убрать сроки действия у уведомлений и дат у исключений.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-11-03
"""

from __future__ import annotations
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
from core.config import get_database_schema

revision: str = "f6a7b8c9d0e1"
down_revision: str | None = "e5f6a7b8c9d0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    op.drop_column("notification_payloads", "valid_from", schema=SCHEMA)
    op.drop_column("notification_payloads", "valid_to", schema=SCHEMA)
    op.drop_column("notification_exclusions", "date_from", schema=SCHEMA)
    op.drop_column("notification_exclusions", "date_to", schema=SCHEMA)


def downgrade() -> None:
    op.add_column(
        "notification_exclusions",
        sa.Column("date_to", sa.Date(), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_exclusions",
        sa.Column("date_from", sa.Date(), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_payloads",
        sa.Column("valid_to", sa.DateTime(), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_payloads",
        sa.Column("valid_from", sa.DateTime(), nullable=True),
        schema=SCHEMA,
    )
