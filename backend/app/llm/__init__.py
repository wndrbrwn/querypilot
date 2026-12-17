from functools import lru_cache

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.base import LLMProvider
from app.llm.openai_provider import OpenAICompatibleProvider


@lru_cache
def _build() -> LLMProvider:
    return OpenAICompatibleProvider(get_settings())


def get_llm_provider() -> LLMProvider:
    """FastAPI 의존성. 키가 없으면 AI 기능만 503 이고 나머지 서비스는 정상 동작합니다."""
    if get_settings().llm_api_key is None:
        raise AppError(503, "LLM_NOT_CONFIGURED", "AI 기능이 설정되지 않았습니다.")
    return _build()
