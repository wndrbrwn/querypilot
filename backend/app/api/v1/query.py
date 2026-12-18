import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.core.errors import AppError
from app.core.rate_limit import limit_by_user
from app.db.session import get_reader_engine
from app.llm import get_llm_provider
from app.llm.base import LLMProvider
from app.schemas.query import AskRequest, AskResponse
from app.services import analysis_service, text_to_sql_service

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["query"])


@router.post(
    "/query", response_model=AskResponse, dependencies=[Depends(limit_by_user("query"))]
)
def ask(
    workspace_id: uuid.UUID,
    body: AskRequest,
    user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
):
    if len(body.question) > settings.question_max_chars:
        raise AppError(422, "QUESTION_TOO_LONG", "질문이 너무 깁니다.")
    a = text_to_sql_service.answer_question(
        db, get_reader_engine(), provider, user, workspace_id, body.question
    )
    o = a.outcome
    return AskResponse(
        question=a.question,
        explanation=a.explanation,
        clarification=a.clarification,
        sql=o.executed_sql if o else None,
        columns=o.columns if o else [],
        rows=analysis_service.json_safe_rows(o.rows) if o else [],
        truncated=o.truncated if o else False,
        run_id=str(o.run_id) if o else None,
        duration_ms=o.duration_ms if o else None,
        attempts=a.attempts,
        intent=a.intent,
        insight=a.insight,
        chart_spec=a.chart_spec,
        agent_run_id=str(a.agent_run_id),
        plan=a.plan,
    )
