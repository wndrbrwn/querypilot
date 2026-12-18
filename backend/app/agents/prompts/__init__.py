"""시스템 프롬프트(텍스트 파일)와 버전.

프롬프트를 코드 밖 파일로 두어 diff 로 변경을 보고, 내용 해시(PROMPT_VERSION)를
agent_runs·평가 리포트에 남겨 "어떤 프롬프트로 나온 답/점수인가"를 추적한다.
"""

import hashlib
from pathlib import Path

_DIR = Path(__file__).parent
NAMES = ("intent", "plan", "sql", "insight")


def load(name: str) -> str:
    return (_DIR / f"{name}.txt").read_text(encoding="utf-8")


def _version() -> str:
    h = hashlib.sha256()
    for name in NAMES:
        h.update(name.encode() + b"\0" + load(name).encode("utf-8") + b"\0")
    return h.hexdigest()[:12]


PROMPT_VERSION = _version()
