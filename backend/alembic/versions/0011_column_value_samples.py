"""source_columns.value_samples (프롬프트용 고유값, ADR 0013)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("source_columns", sa.Column("value_samples", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("source_columns", "value_samples")
