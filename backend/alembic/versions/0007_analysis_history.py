"""analysis history columns on agent_runs, agent_run_id on llm_calls

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("query_run_id", sa.Uuid(), nullable=True))
    op.add_column("agent_runs", sa.Column("sql", sa.Text(), nullable=True))
    op.add_column("agent_runs", sa.Column("row_count", sa.Integer(), nullable=True))
    op.add_column("agent_runs", sa.Column("insight", sa.Text(), nullable=True))
    op.add_column("agent_runs", sa.Column("chart_spec", sa.JSON(), nullable=True))
    op.add_column(
        "agent_runs",
        sa.Column("is_favorite", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_foreign_key(
        op.f("fk_agent_runs_query_run_id_query_runs"),
        "agent_runs", "query_runs", ["query_run_id"], ["id"], ondelete="SET NULL",
    )  # fmt: skip
    op.add_column("llm_calls", sa.Column("agent_run_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_llm_calls_agent_run_id_agent_runs"),
        "llm_calls", "agent_runs", ["agent_run_id"], ["id"], ondelete="SET NULL",
    )  # fmt: skip


def downgrade() -> None:
    op.drop_constraint(op.f("fk_llm_calls_agent_run_id_agent_runs"), "llm_calls", type_="foreignkey")
    op.drop_column("llm_calls", "agent_run_id")
    op.drop_constraint(op.f("fk_agent_runs_query_run_id_query_runs"), "agent_runs", type_="foreignkey")
    for col in ("is_favorite", "chart_spec", "insight", "row_count", "sql", "query_run_id"):
        op.drop_column("agent_runs", col)
