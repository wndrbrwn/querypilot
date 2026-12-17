"""LLM 공급자 추상화. 서비스 코드는 이 인터페이스에만 의존합니다 (공급자 교체 가능)."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMMessage:
    role: str  # "system" | "user"
    content: str


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


class LLMError(Exception):
    """공급자 호출 실패. message 는 사용자에게 보여 줄 수 있는 문구, detail 은 기록용."""

    def __init__(self, code: str, message: str, detail: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail


class LLMProvider(Protocol):
    def complete_json(self, messages: list[LLMMessage]) -> LLMResult: ...
