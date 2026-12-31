"""Add employee profile photos.

Revision ID: c2f84a6d913e
Revises: b8e31f7a246c
"""

from alembic import op
import sqlalchemy as sa


revision = "c2f84a6d913e"
down_revision = "b8e31f7a246c"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "employee_profile_photos",

        sa.Column(
            "profile_id",
            sa.Integer(),
            sa.ForeignKey(
                "employee_profiles.id",
                ondelete="CASCADE",
            ),
            primary_key=True,
        ),

        sa.Column(
            "content",
            sa.LargeBinary(),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.CheckConstraint(
            "octet_length(content) BETWEEN 1 AND 2097152",
            name="ck_employee_photo_size",
        ),
    )


def downgrade():
    op.drop_table("employee_profile_photos")
