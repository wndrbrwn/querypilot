"""OpenAI 호환 공급자. base_url 과 모델은 설정으로 바꿉니다."""

import logging
import time

import openai

from app.core.config import Settings
from app.llm.base import LLMError, LLMMessage, LLMResult

logger = logging.getLogger(__name__)


class OpenAICompatibleProvider:
    def __init__(self, settings: Settings) -> None:
        assert settings.llm_api_key is not None
        self._model = settings.llm_model
        self._client = openai.OpenAI(
            api_key=settings.llm_api_key.get_secret_value(),
            base_url=settings.llm_base_url,
            timeout=settings.llm_timeout_s,
            max_retries=1,
        )

    def complete_json(self, messages: list[LLMMessage]) -> LLMResult:
        started = time.perf_counter()
        try:
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],  # type: ignore[misc]
                response_format={"type": "json_object"},
                temperature=0,
            )
        except openai.APITimeoutError:
            raise LLMError("LLM_TIMEOUT", "AI 응답 시간이 초과되었습니다.") from None
        except openai.APIStatusError as e:
            if e.status_code == 402:
                # 공급자 크레딧 소진: 재시도해도 소용없으므로 별도 코드로 구분한다(평가가 이 경우 중단)
                logger.warning("llm call failed: quota exceeded status=402")
                raise LLMError("LLM_QUOTA_EXCEEDED", "AI 사용 한도를 초과했습니다. 관리자에게 문의해 주세요.") from None
            logger.warning("llm call failed: %s status=%s", type(e).__name__, e.status_code)
            raise LLMError("LLM_FAILED", "AI 호출에 실패했습니다.", type(e).__name__) from None
        except openai.OpenAIError as e:
            # 키·내부 URL 이 섞일 수 있어 예외 문자열 대신 클래스 이름만 기록합니다.
            logger.warning(
                "llm call failed: %s status=%s", type(e).__name__, getattr(e, "status_code", None)
            )
            raise LLMError("LLM_FAILED", "AI 호출에 실패했습니다.", type(e).__name__) from None
        usage = resp.usage
        return LLMResult(
            text=(resp.choices[0].message.content or "") if resp.choices else "",
            model=resp.model or self._model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
