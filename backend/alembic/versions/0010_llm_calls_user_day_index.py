"""llm_calls user/day index (일일 토큰 상한 조회용)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-17
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_llm_calls_user_id_created_at", "llm_calls", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_llm_calls_user_id_created_at", table_name="llm_calls")
