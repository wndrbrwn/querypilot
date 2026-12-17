"""Redis 고정 윈도 레이트리밋. Redis 장애 시에는 fail-open (가용성 우선, DB 계정 잠금이 백스톱)."""

import logging
import time
from collections.abc import Callable
from functools import lru_cache

import redis
from fastapi import Request

from app.core.config import Settings, get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)
WINDOW_SECONDS = 60


@lru_cache
def get_redis() -> redis.Redis:
    s = get_settings()
    return redis.Redis(
        host=s.redis_host,
        port=s.redis_port,
        db=s.redis_db,
        password=s.redis_password.get_secret_value() if s.redis_password else None,
        socket_connect_timeout=0.5,  # 장애 시 요청이 오래 막히지 않도록 짧게
        socket_timeout=0.5,
    )


def check(name: str, identifier: str, limit: int, now: float | None = None) -> None:
    """윈도 안에서 limit 를 넘으면 429. 키에는 식별자(IP/사용자 id)만 들어가고 개인정보는 없다."""
    t = now if now is not None else time.time()
    window = int(t // WINDOW_SECONDS)
    key = f"rl:{name}:{identifier}:{window}"
    try:
        r = get_redis()
        pipe = r.pipeline()
        pipe.incr(key)
        pipe.expire(key, WINDOW_SECONDS + 5)
        count = int(pipe.execute()[0])
    except redis.RedisError:
        logger.warning("rate limit store unavailable; allowing request (name=%s)", name)
        return
    if count > limit:
        retry_after = max(1, int(WINDOW_SECONDS - (t % WINDOW_SECONDS)))
        raise AppError(
            429, "RATE_LIMITED", "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.",
            headers={"Retry-After": str(retry_after)},
        )  # fmt: skip


def _limit_for(settings: Settings, name: str) -> int:
    return getattr(settings, f"rl_{name}_per_min")


def limit_by_ip(name: str) -> Callable[..., None]:
    def dep(request: Request) -> None:
        s = get_settings()
        if s.rate_limit_enabled:
            # X-Forwarded-For 는 위조 가능하므로 쓰지 않는다 (프록시 뒤 배포는 Phase 7 에서 신뢰 프록시 설정)
            check(name, request.client.host if request.client else "unknown", _limit_for(s, name))

    return dep


def limit_by_user(name: str) -> Callable[..., None]:
    """인증 의존성 뒤에서 실행된다 (미인증 요청은 먼저 401)."""
    from app.api.deps import CurrentUser  # 순환 import 방지

    def dep(user: CurrentUser) -> None:
        s = get_settings()
        if s.rate_limit_enabled:
            check(name, str(user.id), _limit_for(s, name))

    return dep


