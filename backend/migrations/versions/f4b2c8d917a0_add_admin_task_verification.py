"""Add admin task verification.

Revision ID: f4b2c8d917a0
Revises: 87efac0e0544
"""

from alembic import op
import sqlalchemy as sa

revision = "f4b2c8d917a0"
down_revision = "87efac0e0544"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column(
        "tasks",
        sa.Column(
            "admin_verification_status",
            sa.String(30),
            server_default="not_requested",
            nullable=False,
        ),
    )

    op.add_column(
        "tasks",
        sa.Column(
            "admin_verification_version",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )

    op.add_column(
        "tasks",
        sa.Column(
            "admin_reviewed_by",
            sa.String(36),
            nullable=True,
        ),
    )

    op.add_column(
        "tasks",
        sa.Column(
            "admin_reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "tasks",
        sa.Column(
            "admin_review_note",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_tasks_admin_reviewed_by_users",
        "tasks",
        "users",
        ["admin_reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_task_admin_verification_status",
        "tasks",
        "admin_verification_status IN "
        "('not_requested', 'awaiting_verification', "
        "'verified', 'changes_requested')",
    )

    op.create_check_constraint(
        "ck_task_admin_verification_version",
        "tasks",
        "admin_verification_version >= 0",
    )

    op.create_index(
        "ix_tasks_admin_verification_status",
        "tasks",
        ["admin_verification_status"],
    )

    # Previously completed tasks still require admin verification.
    op.execute(
        sa.text(
            "UPDATE tasks "
            "SET admin_verification_status = 'awaiting_verification', "
            "admin_verification_version = 1 "
            "WHERE status = 'completed'"
        )
    )

def downgrade():
    op.drop_index(
        "ix_tasks_admin_verification_status",
        table_name="tasks",
    )

    op.drop_constraint(
        "ck_task_admin_verification_version",
        "tasks",
        type_="check",
    )

    op.drop_constraint(
        "ck_task_admin_verification_status",
        "tasks",
        type_="check",
    )

    op.drop_constraint(
        "fk_tasks_admin_reviewed_by_users",
        "tasks",
        type_="foreignkey",
    )

    op.drop_column("tasks", "admin_review_note")
    op.drop_column("tasks", "admin_reviewed_at")
    op.drop_column("tasks", "admin_reviewed_by")
    op.drop_column("tasks", "admin_verification_version")
    op.drop_column("tasks", "admin_verification_status")
