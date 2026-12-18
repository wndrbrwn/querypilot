"""agent_runs.prompt_version (프롬프트 내용 해시, 답변 추적용)

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-18
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("prompt_version", sa.String(length=16), nullable=True))


def downgrade() -> None:
    op.drop_column("agent_runs", "prompt_version")
