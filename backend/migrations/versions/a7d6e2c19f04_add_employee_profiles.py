"""Add employee profiles.

Revision ID: a7d6e2c19f04
Revises: e41c7a9b205d
"""

from alembic import op
import sqlalchemy as sa


revision = "a7d6e2c19f04"
down_revision = "e41c7a9b205d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "employee_profiles",

        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            autoincrement=True,
        ),

        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),

        sa.Column("department", sa.String(100), nullable=True),
        sa.Column("designation", sa.String(150), nullable=True),
        sa.Column("phone", sa.String(30), nullable=True),
        sa.Column("joining_date", sa.Date(), nullable=True),
        sa.Column("employment_type", sa.String(30), nullable=True),
        sa.Column("employment_status", sa.String(30), nullable=True),
        sa.Column("work_mode", sa.String(30), nullable=True),
        sa.Column("work_location", sa.String(150), nullable=True),
        sa.Column("qualification", sa.String(200), nullable=True),
        sa.Column("experience_months", sa.Integer(), nullable=True),

        sa.Column(
            "skills",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),

        sa.Column(
            "reporting_manager_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),

        sa.Column(
            "version",
            sa.Integer(),
            server_default="1",
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.UniqueConstraint(
            "user_id",
            name="uq_employee_profiles_user_id",
        ),

        sa.CheckConstraint(
            "experience_months IS NULL OR experience_months >= 0",
            name="ck_employee_experience",
        ),
    )

    # Create empty employee profiles for existing accounts.
    # Existing user information remains unchanged.

    op.execute(sa.text(
        "INSERT INTO employee_profiles (user_id) "
        "SELECT id FROM users ORDER BY created_at, id"
    ))


def downgrade():
    op.drop_table("employee_profiles")
