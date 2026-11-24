"""Убрать виды: исключения на payload, drop kinds.

Revision ID: h8c9d0e1f2a3
Revises: g7b8c9d0e1f2
Create Date: 2026-11-24
"""

from __future__ import annotations
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
from core.config import get_database_schema

revision: str = "h8c9d0e1f2a3"
down_revision: str | None = "g7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    op.add_column(
        "notification_exclusions",
        sa.Column("payload_id", sa.Uuid(), nullable=True),
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "notification_exclusions_payload_id_fkey",
        "notification_exclusions",
        "notification_payloads",
        ["payload_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_notification_exclusions_payload_id",
        "notification_exclusions",
        ["payload_id"],
        schema=SCHEMA,
    )

    # Исключения с kind_id → по одной строке на каждое неудалённое уведомление вида.
    op.execute(
        sa.text(
            f"""
            INSERT INTO "{SCHEMA}".notification_exclusions (
                id, created_at, updated_at, deleted_at,
                payload_id, username, hostname, reason, is_active
            )
            SELECT
                gen_random_uuid(),
                e.created_at,
                e.updated_at,
                e.deleted_at,
                p.id,
                e.username,
                e.hostname,
                e.reason,
                e.is_active
            FROM "{SCHEMA}".notification_exclusions e
            INNER JOIN "{SCHEMA}".notification_payloads p
                ON p.kind_id = e.kind_id
               AND p.deleted_at IS NULL
            WHERE e.kind_id IS NOT NULL
              AND e.deleted_at IS NULL
            """
        )
    )
    # Старые строки, привязанные к виду, больше не нужны.
    op.execute(
        sa.text(
            f"""
            DELETE FROM "{SCHEMA}".notification_exclusions
            WHERE kind_id IS NOT NULL
            """
        )
    )

    op.drop_index("ix_notification_exclusions_kind_id", table_name="notification_exclusions", schema=SCHEMA)
    op.drop_constraint(
        "notification_exclusions_kind_id_fkey",
        "notification_exclusions",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("notification_exclusions", "kind_id", schema=SCHEMA)
    op.drop_column("notification_exclusions", "is_active", schema=SCHEMA)

    op.drop_index(
        "uq_notification_deliveries_event_active",
        table_name="notification_deliveries",
        schema=SCHEMA,
    )
    op.drop_index("ix_notification_deliveries_kind_id", table_name="notification_deliveries", schema=SCHEMA)
    op.drop_constraint(
        "notification_deliveries_kind_id_fkey",
        "notification_deliveries",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("notification_deliveries", "kind_id", schema=SCHEMA)
    op.create_index(
        "uq_notification_deliveries_event_active",
        "notification_deliveries",
        ["payload_id", "username", "hostname", "event_key"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.drop_index("ix_notification_payloads_kind_id", table_name="notification_payloads", schema=SCHEMA)
    op.drop_constraint(
        "notification_payloads_kind_id_fkey",
        "notification_payloads",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("notification_payloads", "kind_id", schema=SCHEMA)

    op.drop_column("agent_registrations", "kinds", schema=SCHEMA)

    op.drop_index("uq_notification_kinds_code_active", table_name="notification_kinds", schema=SCHEMA)
    op.drop_table("notification_kinds", schema=SCHEMA)


def downgrade() -> None:
    raise NotImplementedError("Откат удаления видов не поддерживается")
