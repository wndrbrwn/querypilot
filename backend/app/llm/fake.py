"""테스트용 Provider. 준비된 응답을 순서대로 돌려주고 받은 메시지를 기록합니다."""

from app.llm.base import LLMError, LLMMessage, LLMResult


class FakeProvider:
    def __init__(self, responses: list[str | LLMError]) -> None:
        self._responses = list(responses)
        self.calls: list[list[LLMMessage]] = []

    def complete_json(self, messages: list[LLMMessage]) -> LLMResult:
        self.calls.append(messages)
        item = self._responses.pop(0)
        if isinstance(item, LLMError):
            raise item
        return LLMResult(item, "fake-model", input_tokens=100, output_tokens=20, latency_ms=5)
