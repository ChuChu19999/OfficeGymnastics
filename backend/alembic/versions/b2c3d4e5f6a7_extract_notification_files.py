"""extract notification files table

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-09-29
"""
from __future__ import annotations
import hashlib
from typing import Sequence, Union
from uuid import uuid4
from alembic import op
import sqlalchemy as sa
from core.config import get_database_schema

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = get_database_schema()


def upgrade() -> None:
    op.create_table(
        "notification_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.add_column("notification_payloads", sa.Column("file_id", sa.Uuid(), nullable=True), schema=SCHEMA)
    op.create_index(
        "ix_notification_payloads_file_id",
        "notification_payloads",
        ["file_id"],
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_notification_payloads_file_id",
        "notification_payloads",
        "notification_files",
        ["file_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="SET NULL",
    )

    bind = op.get_bind()
    rows = (
        bind.execute(
            sa.text(
                f"""
                SELECT id, image_data, image_content_type, image_checksum
                FROM "{SCHEMA}".notification_payloads
                WHERE image_data IS NOT NULL
                """
            )
        )
        .mappings()
        .all()
    )
    for row in rows:
        file_id = uuid4()
        content: bytes = row["image_data"]
        content_type = row["image_content_type"] or "application/octet-stream"
        checksum = row["image_checksum"] or hashlib.sha256(content).hexdigest()
        bind.execute(
            sa.text(
                f"""
                INSERT INTO "{SCHEMA}".notification_files (id, content, content_type, checksum, original_name)
                VALUES (:id, :content, :content_type, :checksum, NULL)
                """
            ),
            {
                "id": file_id,
                "content": content,
                "content_type": content_type,
                "checksum": checksum,
            },
        )
        bind.execute(
            sa.text(
                f'UPDATE "{SCHEMA}".notification_payloads SET file_id = :file_id WHERE id = :payload_id'
            ),
            {"file_id": file_id, "payload_id": row["id"]},
        )

    op.drop_column("notification_payloads", "image_checksum", schema=SCHEMA)
    op.drop_column("notification_payloads", "image_content_type", schema=SCHEMA)
    op.drop_column("notification_payloads", "image_data", schema=SCHEMA)


def downgrade() -> None:
    op.add_column(
        "notification_payloads",
        sa.Column("image_data", sa.LargeBinary(), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_payloads",
        sa.Column("image_content_type", sa.String(length=128), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "notification_payloads",
        sa.Column("image_checksum", sa.String(length=64), nullable=True),
        schema=SCHEMA,
    )
    bind = op.get_bind()
    rows = (
        bind.execute(
            sa.text(
                f"""
                SELECT p.id AS payload_id, f.content, f.content_type, f.checksum
                FROM "{SCHEMA}".notification_payloads p
                JOIN "{SCHEMA}".notification_files f ON f.id = p.file_id
                WHERE p.file_id IS NOT NULL
                """
            )
        )
        .mappings()
        .all()
    )
    for row in rows:
        bind.execute(
            sa.text(
                f"""
                UPDATE "{SCHEMA}".notification_payloads
                SET image_data = :content,
                    image_content_type = :content_type,
                    image_checksum = :checksum
                WHERE id = :payload_id
                """
            ),
            {
                "content": row["content"],
                "content_type": row["content_type"],
                "checksum": row["checksum"],
                "payload_id": row["payload_id"],
            },
        )
    op.drop_constraint(
        "fk_notification_payloads_file_id",
        "notification_payloads",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_index("ix_notification_payloads_file_id", table_name="notification_payloads", schema=SCHEMA)
    op.drop_column("notification_payloads", "file_id", schema=SCHEMA)
    op.drop_table("notification_files", schema=SCHEMA)
