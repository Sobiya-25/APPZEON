"""Add role-based meeting scheduler.

Revision ID: e52b7d9a10c4
Revises: f6a2d8c419e3
"""

from alembic import op
import sqlalchemy as sa


revision = "e52b7d9a10c4"
down_revision = "f6a2d8c419e3"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "business_meetings",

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
            "meeting_type",
            sa.String(30),
            nullable=False,
        ),

        sa.Column(
            "organizer_id",
            sa.String(36),
            sa.ForeignKey(
                "users.id", ondelete="RESTRICT"
            ),
            nullable=False,
        ),

        sa.Column(
            "client_id",
            sa.Integer(),
            sa.ForeignKey(
                "clients.id", ondelete="SET NULL"
            ),
        ),

        sa.Column(
            "project_id",
            sa.String(36),
            sa.ForeignKey(
                "projects.id", ondelete="SET NULL"
            ),
        ),

        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "ends_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column("agenda", sa.String(5000)),
        sa.Column("location", sa.String(250)),
        sa.Column("meeting_url", sa.String(2048)),

        sa.Column(
            "status",
            sa.String(20),
            server_default="scheduled",
            nullable=False,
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
            "meeting_type IN "
            "('client_meeting','project_meeting',"
            "'internal','company_wide')",
            name="ck_business_meeting_type",
        ),

        sa.CheckConstraint(
            "status IN ('scheduled','completed','cancelled')",
            name="ck_business_meeting_status",
        ),

        sa.CheckConstraint(
            "ends_at > starts_at",
            name="ck_business_meeting_time",
        ),
    )

    for column in (
        "meeting_type",
        "organizer_id",
        "client_id",
        "project_id",
        "starts_at",
        "status",
    ):
        op.create_index(
            f"ix_business_meetings_{column}",
            "business_meetings",
            [column],
        )

    op.create_table(
        "meeting_participants",

        sa.Column(
            "meeting_id",
            sa.String(36),
            sa.ForeignKey(
                "business_meetings.id",
                ondelete="CASCADE",
            ),
            primary_key=True,
        ),

        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey(
                "users.id",
                ondelete="CASCADE",
            ),
            primary_key=True,
        ),

        sa.Column(
            "rsvp_status",
            sa.String(20),
            server_default="pending",
            nullable=False,
        ),

        sa.Column(
            "response_note",
            sa.String(1000),
        ),

        sa.Column(
            "responded_at",
            sa.DateTime(timezone=True),
        ),

        sa.Column(
            "invited_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.CheckConstraint(
            "rsvp_status IN "
            "('pending','accepted','declined')",
            name="ck_meeting_participant_rsvp",
        ),
    )

    op.create_index(
        "ix_meeting_participants_user_id",
        "meeting_participants",
        ["user_id"],
    )


def downgrade():
    op.drop_index(
        "ix_meeting_participants_user_id",
        table_name="meeting_participants",
    )

    op.drop_table("meeting_participants")

    for column in (
        "status",
        "starts_at",
        "project_id",
        "client_id",
        "organizer_id",
        "meeting_type",
    ):
        op.drop_index(
            f"ix_business_meetings_{column}",
            table_name="business_meetings",
        )

    op.drop_table("business_meetings")
