"""Add admin daily planner.

Revision ID: b24f8e1c709d
Revises: e52b7d9a10c4
"""

from alembic import op
import sqlalchemy as sa


revision = "b24f8e1c709d"
down_revision = 'e52b7d9a10c4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "admin_plan_items",

        sa.Column(
            "id",
            sa.String(36),
            primary_key=True,
        ),

        sa.Column(
            "title",
            sa.String(150),
            nullable=False,
        ),

        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "category",
            sa.String(30),
            nullable=False,
            server_default="business",
        ),

        sa.Column(
            "plan_date",
            sa.Date(),
            nullable=False,
        ),

        sa.Column(
            "scheduled_time",
            sa.Time(timezone=False),
            nullable=True,
        ),

        sa.Column(
            "priority",
            sa.String(10),
            nullable=False,
            server_default="medium",
        ),

        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),

        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey(
                "users.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "updated_by",
            sa.String(36),
            sa.ForeignKey(
                "users.id",
                ondelete="SET NULL",
            ),
            nullable=True,
        ),

        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),

        sa.CheckConstraint(
            "category IN ('business','interview','onboarding',"
            "'follow_up','review','other')",
            name="ck_admin_plan_category",
        ),

        sa.CheckConstraint(
            "priority IN ('low','medium','high')",
            name="ck_admin_plan_priority",
        ),

        sa.CheckConstraint(
            "status IN ('pending','completed','cancelled')",
            name="ck_admin_plan_status",
        ),
    )

    op.create_index(
        "ix_admin_plan_items_category",
        "admin_plan_items",
        ["category"],
    )

    op.create_index(
        "ix_admin_plan_items_plan_date",
        "admin_plan_items",
        ["plan_date"],
    )

    op.create_index(
        "ix_admin_plan_items_status",
        "admin_plan_items",
        ["status"],
    )


def downgrade():
    op.drop_index(
        "ix_admin_plan_items_status",
        table_name="admin_plan_items",
    )

    op.drop_index(
        "ix_admin_plan_items_plan_date",
        table_name="admin_plan_items",
    )

    op.drop_index(
        "ix_admin_plan_items_category",
        table_name="admin_plan_items",
    )

    op.drop_table("admin_plan_items")
