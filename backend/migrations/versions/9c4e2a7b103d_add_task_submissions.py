"""Add task submission history.

Revision ID: 9c4e2a7b103d
Revises: f4b2c8d917a0
"""

from alembic import op
import sqlalchemy as sa


revision = "9c4e2a7b103d"
down_revision = "f4b2c8d917a0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "task_submissions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("submitted_by", sa.String(36), nullable=True),
        sa.Column("submitted_by_name", sa.String(200), nullable=False),
        sa.Column("completion_description", sa.Text(), nullable=False),
        sa.Column("github_repo_url", sa.String(500), nullable=True),
        sa.Column("branch_name", sa.String(200), nullable=True),
        sa.Column("github_pr_url", sa.String(500), nullable=True),
        sa.Column("testing_notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"], ["tasks.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by"], ["users.id"], ondelete="SET NULL"
        ),
    )

    op.create_index(
        "ix_task_submissions_task_id",
        "task_submissions",
        ["task_id"],
    )


def downgrade():
    op.drop_index(
        "ix_task_submissions_task_id",
        table_name="task_submissions",
    )
    op.drop_table("task_submissions")
