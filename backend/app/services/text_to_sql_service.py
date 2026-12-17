"""질문 → LangGraph 워크플로(app/agents) → 응답. 기록: agent_runs, agent_steps, query_runs, llm_calls."""

import time
import uuid
from dataclasses import dataclass

from langgraph.errors import GraphRecursionError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.agents.text_to_sql_graph import (
    RECURSION_LIMIT,
    SQL_PROMPT,
    AgentContext,
    build_graph,
)
from app.core.errors import AppError
from app.llm.base import LLMMessage, LLMProvider
from app.models.agent_run import (
    RUN_CLARIFICATION,
    RUN_FAILED,
    RUN_RUNNING,
    RUN_SUCCESS,
    AgentRun,
)
from app.models.user import User
from app.repositories import data_repository
from app.services import query_service, workspace_service
from app.services.data_service import require_writer
from app.services.schema_context import build_schema_context


@dataclass(frozen=True)
class Answer:
    question: str
    explanation: str
    clarification: str | None
    outcome: query_service.QueryOutcome | None
    attempts: int
    intent: str | None
    insight: str | None
    chart_spec: dict | None
    agent_run_id: uuid.UUID


def _sensitive_columns(db: Session, ws_id: uuid.UUID) -> frozenset[str]:
    return frozenset(
        c.name.lower()
        for s in data_repository.list_sources(db, ws_id)
        for t in s.tables
        for c in t.columns
        if c.is_sensitive
    )


def answer_question(
    db: Session,
    reader: Engine,
    provider: LLMProvider,
    user: User,
    workspace_id: uuid.UUID,
    question: str,
) -> Answer:
    ws, role = workspace_service.get_workspace(db, user, workspace_id)  # 비멤버는 404
    require_writer(role)  # LLM 비용이 드는 기능이므로 owner/editor 만
    schema_ctx = build_schema_context(db, ws.id)
    if schema_ctx is None:
        raise AppError(409, "NO_DATA_SOURCE", "먼저 데이터 소스를 추가해 주세요.")

    run = AgentRun(workspace_id=ws.id, user_id=user.id, question=question, status=RUN_RUNNING)
    db.add(run)
    db.commit()
    started = time.perf_counter()
    ctx = AgentContext(
        db=db, reader=reader, provider=provider, user=user, ws_id=ws.id, run_id=run.id,
        question=question, schema_ctx=schema_ctx, sensitive_columns=_sensitive_columns(db, ws.id),
    )  # fmt: skip

    def finish(status: str, error_code: str | None = None, state: dict | None = None) -> None:
        run.status = status
        run.error_code = error_code
        run.intent = (state or {}).get("intent")
        run.attempts = (state or {}).get("attempt", 0)
        run.input_tokens, run.output_tokens = ctx.in_tokens, ctx.out_tokens
        run.duration_ms = int((time.perf_counter() - started) * 1000)
        o = (state or {}).get("outcome")
        if o is not None:
            run.query_run_id, run.sql, run.row_count = o.run_id, o.executed_sql, len(o.rows)
            run.insight, run.chart_spec = state.get("insight"), state.get("chart_spec")
        db.commit()

    initial = {
        "messages": [
            LLMMessage("system", SQL_PROMPT + schema_ctx),
            LLMMessage("user", f"<question>\n{question}\n</question>"),
        ],
        "attempt": 0,
    }
    try:
        state = build_graph(ctx).invoke(initial, {"recursion_limit": RECURSION_LIMIT})
    except GraphRecursionError:
        finish(RUN_FAILED, "AGENT_STEP_LIMIT")
        raise AppError(422, "AGENT_STEP_LIMIT", "분석 단계 수 한도를 초과했습니다.") from None
    except AppError as e:
        finish(RUN_FAILED, e.code)
        raise
    except Exception:
        finish(RUN_FAILED, "INTERNAL_ERROR")
        raise

    outcome = state.get("outcome")
    err = state.get("error")
    if outcome is None and err is not None:  # 재시도 한도 소진
        finish(RUN_FAILED, err.code, state)
        raise err
    clar = state.get("clarification") if outcome is None else None
    finish(RUN_CLARIFICATION if outcome is None else RUN_SUCCESS, None, state)
    return Answer(
        question=question,
        explanation=state.get("explanation") or "",
        clarification=clar,
        outcome=outcome,
        attempts=state.get("attempt", 0),
        intent=state.get("intent"),
        insight=state.get("insight"),
        chart_spec=state.get("chart_spec"),
        agent_run_id=run.id,
    )
