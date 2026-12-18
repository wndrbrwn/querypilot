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


class RoutedFakeProvider:
    """시스템 프롬프트로 용도를 구분해 응답하는 테스트용 Provider (에이전트 흐름용).

    intent / insight 는 고정 응답, sqls 는 SQL 생성 호출마다 하나씩 소비합니다.
    """

    def __init__(
        self, sqls: list[str | LLMError], intent: str | LLMError, insight: str | LLMError,
        plan: str | LLMError = '{"steps": []}',
    ):  # fmt: skip
        self.sqls = list(sqls)
        self.plan = plan
        self.intent = intent
        self.insight = insight
        self.calls: list[list[LLMMessage]] = []

    @property
    def sql_calls(self) -> list[list[LLMMessage]]:
        return [c for c in self.calls if self._kind(c) == "sql"]

    @staticmethod
    def _kind(messages: list[LLMMessage]) -> str:
        head = messages[0].content
        if head.startswith("You are an intent classifier"):
            return "intent"
        if head.startswith("You write short data insights"):
            return "insight"
        if head.startswith("You plan SQL analyses"):
            return "plan"
        return "sql"

    def complete_json(self, messages: list[LLMMessage]) -> LLMResult:
        self.calls.append(messages)
        kind = self._kind(messages)
        fixed = {"intent": self.intent, "insight": self.insight, "plan": self.plan}
        item = self.sqls.pop(0) if kind == "sql" else fixed[kind]
        if isinstance(item, LLMError):
            raise item
        return LLMResult(item, "fake-model", input_tokens=100, output_tokens=20, latency_ms=5)
