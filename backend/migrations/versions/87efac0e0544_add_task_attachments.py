"""add task attachments

Revision ID: 87efac0e0544
Revises: ddaefdc1c419
Create Date: 2026-12-24 21:13:11.001318
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "87efac0e0544"
down_revision: Union[str, Sequence[str], None] = "ddaefdc1c419"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "task_attachments",

        sa.Column(
            "id",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "task_id",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "uploaded_by",
            sa.String(length=36),
            nullable=True,
        ),

        sa.Column(
            "original_name",
            sa.String(length=255),
            nullable=False,
        ),

        sa.Column(
            "content_type",
            sa.String(length=100),
            nullable=False,
        ),

        sa.Column(
            "size_bytes",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "sha256",
            sa.String(length=64),
            nullable=False,
        ),

        sa.Column(
            "content",
            sa.LargeBinary(),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 10485760",
            name="ck_task_attachment_size",
        ),

        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            ondelete="CASCADE",
        ),

        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["users.id"],
            ondelete="SET NULL",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_task_attachments_task_id"),
        "task_attachments",
        ["task_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_task_attachments_task_id"),
        table_name="task_attachments",
    )

    op.drop_table("task_attachments")
