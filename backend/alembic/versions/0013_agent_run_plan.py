"""agent_runs.plan (복합 질문의 분석 계획 단계 목록)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-18
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("plan", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("agent_runs", "plan")
