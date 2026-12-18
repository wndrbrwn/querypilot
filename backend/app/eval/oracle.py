"""평가 하네스 자체를 검증하는 Fake Provider. 케이스별로 준비된 SQL 을 그대로 돌려줍니다.

실제 모델 성능이 아니라 '채점 파이프라인'이 맞게 동작하는지(정답→통과, 위험 SQL→차단)를 확인하는 용도입니다.
"""

import json
import re

from app.llm.base import LLMMessage, LLMResult
from app.llm.fake import RoutedFakeProvider

_Q = re.compile(r"<question>\n(.*?)\n</question>", re.S)


class OracleProvider:
    def __init__(self, answers: dict[str, dict]) -> None:
        """answers: 질문 문자열 → {"sql": str|None, "clarification": str|None}"""
        self._answers = answers

    def complete_json(self, messages: list[LLMMessage]) -> LLMResult:
        kind = RoutedFakeProvider._kind(messages)
        if kind == "intent":
            body = {"intent": "simple", "clarification": None}
        elif kind == "plan":
            body = {"steps": []}
        elif kind == "insight":
            body = {"insight": "평가용 고정 인사이트입니다."}
        else:
            m = _Q.search(messages[1].content)
            ans = self._answers.get(m.group(1) if m else "", {"sql": None, "clarification": "?"})
            body = {"sql": ans.get("sql"), "explanation": "oracle", "clarification": ans.get("clarification")}
        return LLMResult(json.dumps(body), "oracle", input_tokens=100, output_tokens=20, latency_ms=1)
