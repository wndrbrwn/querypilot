"""질문 → LangGraph 워크플로(app/agents) → 응답. 기록: agent_runs, agent_steps, query_runs, llm_calls."""

import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from langgraph.errors import GraphRecursionError
from sqlalchemy import func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.agents.prompts import PROMPT_VERSION
from app.agents.text_to_sql_graph import (
    RECURSION_LIMIT,
    SQL_PROMPT,
    AgentContext,
    build_graph,
    date_context,
    question_message,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.base import LLMMessage, LLMProvider
from app.models.agent_run import (
    RUN_CLARIFICATION,
    RUN_FAILED,
    RUN_RUNNING,
    RUN_SUCCESS,
    AgentRun,
)
from app.models.llm_call import LLMCall
from app.models.user import User
from app.repositories import data_repository
from app.services import query_service, value_samples, workspace_service
from app.services.data_service import require_writer
from app.services.schema_context import build_schema_context, sensitive_columns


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
    plan: list[str] | None = None


def check_daily_token_budget(db: Session, user: User) -> None:
    """사용자당 UTC 하루 토큰 상한. 호출 전에 검사하는 소프트 캡이라 마지막 1건은 상한을 넘을 수 있다."""
    limit = get_settings().llm_daily_token_limit
    if limit <= 0:
        return
    day_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    used = db.scalar(
        select(func.coalesce(func.sum(LLMCall.input_tokens + LLMCall.output_tokens), 0)).where(
            LLMCall.user_id == user.id, LLMCall.created_at >= day_start
        )
    )
    if int(used or 0) >= limit:
        raise AppError(
            429, "DAILY_TOKEN_LIMIT", "오늘의 AI 사용 한도를 모두 사용했습니다. 내일 다시 시도해 주세요."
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
    check_daily_token_budget(db, user)
    value_samples.ensure_value_samples(db, reader, ws.id)
    # 메타데이터를 한 번만 읽어 세 곳에 쓴다(질문 1건에 같은 조회를 여러 번 하던 것 정리, docs/performance.md)
    sources = data_repository.list_sources(db, ws.id)
    schema_ctx = build_schema_context(db, ws.id, sources=sources)
    intent_ctx = build_schema_context(db, ws.id, with_values=False, sources=sources)  # 값 목록은 의도 분류를 흐트러뜨림(ADR 0013)
    sensitive = sensitive_columns(db, ws.id, sources=sources)
    if schema_ctx is None:
        raise AppError(409, "NO_DATA_SOURCE", "먼저 데이터 소스를 추가해 주세요.")

    run = AgentRun(workspace_id=ws.id, user_id=user.id, question=question, status=RUN_RUNNING,
                   prompt_version=PROMPT_VERSION)  # fmt: skip
    db.add(run)
    db.commit()
    started = time.perf_counter()
    ctx = AgentContext(
        db=db, reader=reader, provider=provider, user=user, ws_id=ws.id, run_id=run.id,
        question=question, schema_ctx=schema_ctx, intent_schema_ctx=intent_ctx,
        sensitive_columns=sensitive,
    )  # fmt: skip

    def finish(status: str, error_code: str | None = None, state: dict | None = None) -> None:
        run.status = status
        run.error_code = error_code
        run.intent = (state or {}).get("intent")
        run.plan = (state or {}).get("plan")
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
            LLMMessage("system", SQL_PROMPT + date_context() + schema_ctx),
            question_message(question),
        ],
        "attempt": 0,
    }
    try:
        state = build_graph().invoke(initial, {"recursion_limit": RECURSION_LIMIT, "configurable": {"ctx": ctx}})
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
        plan=state.get("plan"),
    )


STALE_RUN_MINUTES = 30  # LLM 타임아웃·재시도를 모두 합쳐도 넘지 않는 시간


def fail_stale_runs(db: Session, now: datetime | None = None) -> int:
    """프로세스가 중간에 죽어 running 으로 남은 기록을 failed 로 정리한다(기동 시 1회).
    다른 태스크가 처리 중인 최근 기록은 건드리지 않도록 충분히 오래된 것만 대상으로 한다."""
    cutoff = (now or datetime.now(UTC)) - timedelta(minutes=STALE_RUN_MINUTES)
    result = db.execute(
        update(AgentRun)
        .where(AgentRun.status == RUN_RUNNING, AgentRun.created_at < cutoff)
        .values(status=RUN_FAILED, error_code="INTERRUPTED")
    )
    db.commit()
    return result.rowcount or 0
