"""Add private personal todos.

Revision ID: e41c7a9b205d
Revises: d83f1b2c649e
"""

from alembic import op
import sqlalchemy as sa


revision = "e41c7a9b205d"
down_revision = "d83f1b2c649e"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "personal_todos",

        sa.Column(
            "id",
            sa.String(36),
            primary_key=True,
        ),

        sa.Column(
            "owner_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),

        sa.Column(
            "title",
            sa.String(200),
            nullable=False,
        ),

        sa.Column(
            "notes",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "priority",
            sa.String(20),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
        ),

        sa.Column(
            "due_date",
            sa.Date(),
            nullable=True,
        ),

        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_personal_todo_priority",
        ),

        sa.CheckConstraint(
            "status IN ('pending', 'completed')",
            name="ck_personal_todo_status",
        ),

        sa.CheckConstraint(
            "version >= 1",
            name="ck_personal_todo_version",
        ),

        sa.CheckConstraint(
            "(status = 'pending' AND completed_at IS NULL) OR "
            "(status = 'completed' AND completed_at IS NOT NULL)",
            name="ck_personal_todo_completion",
        ),
    )

    op.create_index(
        "ix_personal_todos_owner_id",
        "personal_todos",
        ["owner_id"],
    )


def downgrade():
    op.drop_index(
        "ix_personal_todos_owner_id",
        table_name="personal_todos",
    )

    op.drop_table("personal_todos")
