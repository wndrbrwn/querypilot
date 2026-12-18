import httpx
import openai
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.llm.base import LLMError, LLMMessage
from app.llm.openai_provider import OpenAICompatibleProvider


def _provider(status: int, body: dict) -> OpenAICompatibleProvider:
    p = OpenAICompatibleProvider(get_settings().model_copy(update={"llm_api_key": SecretStr("test-key")}))
    transport = httpx.MockTransport(lambda req: httpx.Response(status, json=body))
    p._client = openai.OpenAI(
        api_key="test-key", base_url="http://llm.test/v1", max_retries=0, http_client=httpx.Client(transport=transport)
    )
    return p


MSG = [LLMMessage("user", "hi")]


def test_quota_exceeded_has_its_own_code():
    with pytest.raises(LLMError) as e:
        _provider(402, {"error": {"message": "credits"}}).complete_json(MSG)
    assert e.value.code == "LLM_QUOTA_EXCEEDED"
    assert "credits" not in e.value.message  # 공급자 원문을 사용자에게 그대로 노출하지 않는다


def test_other_status_errors_are_generic():
    with pytest.raises(LLMError) as e:
        _provider(500, {"error": {"message": "boom"}}).complete_json(MSG)
    assert e.value.code == "LLM_FAILED"


def test_success_parses_usage():
    body = {
        "id": "x", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
    }  # fmt: skip
    r = _provider(200, body).complete_json(MSG)
    assert (r.text, r.input_tokens, r.output_tokens) == ("{}", 3, 1)

