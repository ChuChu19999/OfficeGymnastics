"""Режим исключения на уведомлении: exclude / include_only.

Revision ID: i9d0e1f2a3b4
Revises: h8c9d0e1f2a3
Create Date: 2026-12-11
"""

from __future__ import annotations
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
from core.config import get_database_schema

revision: str = "i9d0e1f2a3b4"
down_revision: str | None = "h8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    op.add_column(
        "notification_payloads",
        sa.Column(
            "exclusion_mode",
            sa.String(length=32),
            nullable=False,
            server_default="exclude",
        ),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_notification_payloads_exclusion_mode",
        "notification_payloads",
        "exclusion_mode IN ('exclude', 'include_only')",
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_notification_payloads_exclusion_mode",
        "notification_payloads",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_column("notification_payloads", "exclusion_mode", schema=SCHEMA)
