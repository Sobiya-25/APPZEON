"""Add round-based recruitment and structured feedback."""

from alembic import op
import sqlalchemy as sa

revision = "d82f3a16b907"
down_revision = "c65a91d842e7"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('hr_hiring_requests', sa.Column("required_rounds", sa.Integer(), nullable=False, server_default=sa.text("2")))
    op.add_column('hr_interviews', sa.Column("round_number", sa.Integer(), nullable=True))
    op.add_column('hr_interviews', sa.Column("round_type", sa.String(30), nullable=True))
    op.add_column('hr_interviews', sa.Column("technical_score", sa.Integer(), nullable=True))
    op.add_column('hr_interviews', sa.Column("communication_score", sa.Integer(), nullable=True))
    op.add_column('hr_interviews', sa.Column("problem_solving_score", sa.Integer(), nullable=True))
    op.add_column('hr_interviews', sa.Column("recommendation", sa.String(20), nullable=True))
    op.add_column('hr_interviews', sa.Column("review_status", sa.String(20), nullable=True))
    op.add_column('hr_interviews', sa.Column("review_notes", sa.Text(), nullable=True))
    op.add_column('hr_interviews', sa.Column("reviewed_by", sa.String(36), nullable=True))
    op.add_column('hr_interviews', sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))

def downgrade():
    op.drop_column('hr_interviews', 'reviewed_at')
    op.drop_column('hr_interviews', 'reviewed_by')
    op.drop_column('hr_interviews', 'review_notes')
    op.drop_column('hr_interviews', 'review_status')
    op.drop_column('hr_interviews', 'recommendation')
    op.drop_column('hr_interviews', 'problem_solving_score')
    op.drop_column('hr_interviews', 'communication_score')
    op.drop_column('hr_interviews', 'technical_score')
    op.drop_column('hr_interviews', 'round_type')
    op.drop_column('hr_interviews', 'round_number')
    op.drop_column('hr_hiring_requests', 'required_rounds')
