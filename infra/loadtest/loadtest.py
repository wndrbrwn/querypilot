"""질문 API 동시성 부하 테스트 (LLM 은 1초 지연 스텁, 비용 0).

실행(PowerShell, 저장소 루트):
  docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.e2e.yml -f infra/docker-compose.load.yml up -d backend llm-stub
  # 부하 생성기는 백엔드와 CPU 를 나눠 쓰지 않도록 별도 컨테이너에서 실행한다
  Get-Content infra/loadtest/loadtest.py | docker run --rm -i --network querypilot_default -e LOADTEST_BASE=http://backend:8000 querypilot-backend python - 1 30 100 200
  (끝나면 npm run e2e:down 과 같은 방식으로 backend 를 원래 설정으로 다시 띄운다)
인자: 동시 요청 수 목록. 각 단계는 동시 요청 수만큼의 질문을 한꺼번에 보내고 지연·처리량·오류를 잰다.
"""

import statistics
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

import os

BASE = os.environ.get("LOADTEST_BASE", "http://localhost:8000") + "/api/v1"
QUESTION = "지역별 고객 수를 보여 주세요."


def setup() -> tuple[dict, str]:
    c = httpx.Client(base_url=BASE, timeout=30)
    email = f"load-{uuid.uuid4().hex[:8]}@example.com"
    assert c.post("/auth/register", json={"email": email, "password": "correct-horse-1"}).status_code == 201
    ws = c.post("/workspaces", json={"name": "load"}).json()["id"]
    assert c.post(f"/workspaces/{ws}/data-sources/sample").status_code == 201
    return dict(c.cookies), ws


def ask(cookies: dict, ws: str) -> tuple[int, float]:
    started = time.perf_counter()
    with httpx.Client(base_url=BASE, cookies=cookies, timeout=120) as c:
        r = c.post(f"/workspaces/{ws}/query", json={"question": QUESTION})
    return r.status_code, time.perf_counter() - started


def main(levels: list[int]) -> None:
    cookies, ws = setup()
    ask(cookies, ws)  # 워밍업(값 샘플 계산 등 최초 1회 작업)
    print("| 동시 요청 | 성공 | 실패(코드) | 평균(s) | p95(s) | 최대(s) | 전체(s) | 처리량(req/s) |")
    print("|---|---|---|---|---|---|---|---|")
    for n in levels:
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=n) as pool:
            results = list(pool.map(lambda _: ask(cookies, ws), range(n)))
        wall = time.perf_counter() - t0
        lat = sorted(t for s, t in results if s == 200)
        bad = sorted({s for s, _ in results if s != 200})
        p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else 0
        avg = statistics.fmean(lat) if lat else 0
        print(
            f"| {n} | {len(lat)} | {n - len(lat)} {bad or ''} | {avg:.2f} | {p95:.2f} | "
            f"{max(lat, default=0):.2f} | {wall:.2f} | {len(lat) / wall:.2f} |"
        )


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or [1, 10, 30])
