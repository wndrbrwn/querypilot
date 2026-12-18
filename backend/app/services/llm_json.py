"""LLM 호출 1회 + llm_calls 기록 + JSON 객체 파싱. 에이전트 노드와 서비스가 공통으로 씁니다."""

import hashlib
import json
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import release_connection
from app.llm.base import LLMError, LLMMessage, LLMProvider
from app.models.llm_call import STATUS_ERROR, STATUS_SUCCESS, LLMCall
from app.models.user import User


@dataclass(frozen=True)
class JsonReply:
    data: dict[str, Any]
    input_tokens: int
    output_tokens: int


def _record_call(db: Session, *, workspace_id, user_id, purpose, agent_run_id, model, status, error_code,
                 usage, prompt_chars, digest) -> None:  # fmt: skip
    s = get_settings()
    cost = (
        Decimal(usage[0]) * Decimal(str(s.llm_input_price_per_1m))
        + Decimal(usage[1]) * Decimal(str(s.llm_output_price_per_1m))
    ) / Decimal(1_000_000)
    db.add(
        LLMCall(
            workspace_id=workspace_id, user_id=user_id, purpose=purpose, model=model,
            status=status, error_code=error_code, agent_run_id=agent_run_id, input_tokens=usage[0], output_tokens=usage[1],
            latency_ms=usage[2], cost_usd=cost, prompt_sha256=digest, prompt_chars=prompt_chars,
        )
    )  # fmt: skip
    db.commit()


def call_json(
    db: Session,
    provider: LLMProvider,
    ws_id: uuid.UUID,
    user: User,
    purpose: str,
    messages: list[LLMMessage],
    agent_run_id: uuid.UUID | None = None,
) -> JsonReply:
    joined = "\n".join(m.content for m in messages)
    common = dict(
        workspace_id=ws_id, user_id=user.id, purpose=purpose, prompt_chars=len(joined),
        agent_run_id=agent_run_id,
        digest=hashlib.sha256(joined.encode()).hexdigest(),
    )  # fmt: skip
    release_connection(db)
    try:
        result = provider.complete_json(messages)
    except LLMError as e:
        _record_call(
            db, **common, model=get_settings().llm_model, status=STATUS_ERROR,
            error_code=e.code, usage=(0, 0, 0),
        )  # fmt: skip
        status = {"LLM_TIMEOUT": 504, "LLM_QUOTA_EXCEEDED": 503}.get(e.code, 502)
        raise AppError(status, e.code, e.message) from None
    _record_call(
        db, **common, model=result.model, status=STATUS_SUCCESS, error_code=None,
        usage=(result.input_tokens, result.output_tokens, result.latency_ms),
    )  # fmt: skip
    try:
        data = json.loads(result.text)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise AppError(502, "LLM_BAD_OUTPUT", "AI 응답을 해석하지 못했습니다.")
    return JsonReply(data, result.input_tokens, result.output_tokens)


def opt_str(data: dict[str, Any], key: str) -> str | None:
    """없거나 null 이면 None, 문자열이 아니면 LLM_BAD_OUTPUT."""
    v = data.get(key)
    if v is not None and not isinstance(v, str):
        raise AppError(502, "LLM_BAD_OUTPUT", "AI 응답을 해석하지 못했습니다.")
    return v
