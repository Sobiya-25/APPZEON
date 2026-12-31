"""Add employee emergency contacts.

Revision ID: b8e31f7a246c
Revises: a7d6e2c19f04
"""

from alembic import op
import sqlalchemy as sa


revision = "b8e31f7a246c"
down_revision = "a7d6e2c19f04"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "employee_profiles",
        sa.Column(
            "emergency_contact_name",
            sa.String(length=100),
            nullable=True,
        ),
    )

    op.add_column(
        "employee_profiles",
        sa.Column(
            "emergency_contact_relationship",
            sa.String(length=50),
            nullable=True,
        ),
    )

    op.add_column(
        "employee_profiles",
        sa.Column(
            "emergency_contact_phone",
            sa.String(length=30),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column(
        "employee_profiles",
        "emergency_contact_phone",
    )
    op.drop_column(
        "employee_profiles",
        "emergency_contact_relationship",
    )
    op.drop_column(
        "employee_profiles",
        "emergency_contact_name",
    )
