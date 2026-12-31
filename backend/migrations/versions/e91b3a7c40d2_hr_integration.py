"""HR interviewer authorization and final hiring approval history."""

from alembic import op
import sqlalchemy as sa

revision = "e91b3a7c40d2"
down_revision = "d82f3a16b907"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("can_conduct_interviews", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("hr_candidates", sa.Column("extra_rounds", sa.Integer(), nullable=False, server_default="0"))
    op.create_table(
        "hr_hiring_approvals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("hr_candidates.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requested_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("hr_recommendation", sa.String(20), nullable=False),
        sa.Column("hr_notes", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("decided_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admin_notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_hr_hiring_approvals_candidate_id", "hr_hiring_approvals", ["candidate_id"])
    op.create_index("uq_hr_pending_approval", "hr_hiring_approvals", ["candidate_id"], unique=True,
                    postgresql_where=sa.text("status = 'pending'"))

def downgrade():
    # Refuse destructive downgrade if new approval or authorization data exists.
    bind = op.get_bind()
    if (bind.execute(sa.text("SELECT 1 FROM hr_hiring_approvals LIMIT 1")).first()
        or bind.execute(sa.text("SELECT 1 FROM users WHERE can_conduct_interviews LIMIT 1")).first()
        or bind.execute(sa.text("SELECT 1 FROM hr_candidates WHERE extra_rounds <> 0 LIMIT 1")).first()):
        raise RuntimeError("Preserve hiring approvals and interviewer permissions before downgrading.")
    op.drop_index("uq_hr_pending_approval", table_name="hr_hiring_approvals")
    op.drop_index("ix_hr_hiring_approvals_candidate_id", table_name="hr_hiring_approvals")
    op.drop_table("hr_hiring_approvals")
    op.drop_column("hr_candidates", "extra_rounds")
    op.drop_column("users", "can_conduct_interviews")
