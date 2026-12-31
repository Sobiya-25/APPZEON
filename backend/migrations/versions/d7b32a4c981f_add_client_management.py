"""Add client management.

Revision ID: d7b32a4c981f
Revises: c2f84a6d913e
"""

from alembic import op
import sqlalchemy as sa

revision = "d7b32a4c981f"
down_revision = "c2f84a6d913e"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "clients",

        sa.Column(
            "id", sa.Integer(),
            primary_key=True, autoincrement=True,
        ),

        sa.Column(
            "name", sa.String(150), nullable=False
        ),

        sa.Column("company", sa.String(200)),
        sa.Column("email", sa.String(255)),
        sa.Column("phone", sa.String(30)),
        sa.Column("industry", sa.String(100)),
        sa.Column("requirements", sa.String(5000)),
        sa.Column("notes", sa.String(5000)),

        sa.Column(
            "status",
            sa.String(30),
            server_default="new",
            nullable=False,
        ),

        sa.Column("follow_up_date", sa.Date()),

        sa.Column(
            "assigned_manager_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),

        sa.Column(
            "created_by",
            sa.String(36),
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
            "status IN ('new', 'in_discussion', 'proposal', "
            "'negotiating', 'confirmed', 'inactive')",
            name="ck_client_status",
        ),
    )

    op.create_index(
        "ix_clients_status",
        "clients",
        ["status"],
    )

    op.create_index(
        "ix_clients_follow_up_date",
        "clients",
        ["follow_up_date"],
    )

    op.create_table(
        "client_project_links",

        sa.Column(
            "project_id",
            sa.String(36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            primary_key=True,
        ),

        sa.Column(
            "client_id",
            sa.Integer(),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_client_project_links_client_id",
        "client_project_links",
        ["client_id"],
    )

def downgrade():
    op.drop_table("client_project_links")
    op.drop_table("clients")
