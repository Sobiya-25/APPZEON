"""Add client project requirements.

Revision ID: f6a2d8c419e3
Revises: d7b32a4c981f
"""

from alembic import op
import sqlalchemy as sa

revision = "f6a2d8c419e3"
down_revision = "d7b32a4c981f"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "client_requirements",

        sa.Column(
            "id", sa.Integer(),
            primary_key=True,
            autoincrement=True,
        ),

        sa.Column(
            "client_id", sa.Integer(),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),

        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("service_type", sa.String(30), nullable=False),
        sa.Column("platform", sa.String(30)),
        sa.Column("requirements", sa.String(5000)),
        sa.Column("proposal_notes", sa.String(5000)),
        sa.Column("estimated_budget", sa.Numeric(14, 2)),

        sa.Column(
            "budget_currency", sa.String(3),
            server_default="INR", nullable=False,
        ),

        sa.Column("delivery_date", sa.Date()),

        sa.Column(
            "requirement_status", sa.String(30),
            server_default="pending", nullable=False,
        ),

        sa.Column(
            "proposal_status", sa.String(30),
            server_default="not_sent", nullable=False,
        ),

        sa.Column(
            "project_id", sa.String(36),
            sa.ForeignKey(
                "client_project_links.project_id",
                ondelete="SET NULL",
            ),
        ),

        sa.Column(
            "created_by", sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),

        sa.Column(
            "version", sa.Integer(),
            server_default="1", nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.CheckConstraint(
            "estimated_budget IS NULL OR estimated_budget >= 0",
            name="ck_client_requirement_budget",
        ),

        sa.CheckConstraint(
            "requirement_status IN "
            "('pending','in_discussion','finalized','cancelled')",
            name="ck_client_requirement_status",
        ),

        sa.CheckConstraint(
            "proposal_status IN "
            "('not_sent','sent','negotiating','approved','rejected')",
            name="ck_client_requirement_proposal",
        ),

        sa.CheckConstraint(
            "project_id IS NULL OR "
            "(requirement_status = 'finalized' "
            "AND proposal_status = 'approved')",
            name="ck_client_requirement_project",
        ),
    )

    op.create_index(
        "ix_client_requirements_client_id",
        "client_requirements",
        ["client_id"],
    )

    op.create_index(
        "ix_client_requirements_project_id",
        "client_requirements",
        ["project_id"],
    )

def downgrade():
    op.drop_index(
        "ix_client_requirements_project_id",
        table_name="client_requirements",
    )

    op.drop_index(
        "ix_client_requirements_client_id",
        table_name="client_requirements",
    )

    op.drop_table("client_requirements")
