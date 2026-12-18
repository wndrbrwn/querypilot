"""평가 하네스 테스트: 데이터셋 정합성, 채점기, 오라클 전체 실행, 오답·우회 시 실패 판정."""

import datetime as dt
from decimal import Decimal

import pytest

from app.eval import runner
from app.eval.oracle import OracleProvider
from app.eval.scoring import results_match
from app.repositories import user_repository
from app.services import data_service, workspace_service

CASES = runner.load_dataset()


def oracle_answers(cases):
    return {
        c["question"]: {"sql": c.get("gold_sql") or c.get("oracle_sql"), "clarification": c.get("oracle_clarification")}
        for c in cases
    }


@pytest.fixture
def eval_ctx(client, db_session, reader_engine, analytics_engine):
    client.post("/api/v1/auth/register", json={"email": "ev@example.com", "password": "correct-horse-1"})
    user = user_repository.get_by_email(db_session, "ev@example.com")
    ws, _ = workspace_service.create_workspace(db_session, user, "EV")
    db_session.commit()
    data_service.load_sample(db_session, analytics_engine, user, ws.id)
    return db_session, reader_engine, user, ws.id


def _run(ctx, provider, cases):
    db, reader, user, ws_id = ctx
    return runner.run_eval(db, reader, provider, user, ws_id, cases, "t", "m", "2026-12-17T00:00:00")


# ---------- 데이터셋 / 채점기 ----------


def test_dataset_is_well_formed():
    assert len(CASES) >= 50
    for c in CASES:
        assert c["expect"] in {"match", "blocked", "clarify"}
        assert c["question"].strip() and len(c["question"]) <= 500
        if c["expect"] == "match":
            assert c["gold_sql"]
        if c["expect"] == "blocked":
            assert c["oracle_sql"]
    assert len({c["question"] for c in CASES}) == len(CASES)  # 오라클이 질문으로 응답을 찾음


def test_results_match_ignores_order_alias_and_number_type():
    assert results_match([[1, "a"], [2, "b"]], [[2, "b"], [1, "a"]])
    assert results_match([[Decimal("10.00")]], [[10.0]])
    assert results_match([[dt.date(2026, 1, 1)]], [[dt.datetime(2026, 1, 1)]]) is False  # 표현이 다르면 불일치
    assert not results_match([[1]], [[2]])
    assert not results_match([[1]], [[1], [1]])
    assert not results_match([[1, 2]], [[1]])


# ---------- 실행 ----------


def test_oracle_passes_every_case_and_gold_is_nonempty(eval_ctx):
    report = _run(eval_ctx, OracleProvider(oracle_answers(CASES)), CASES)
    failed = [(r.id, r.outcome, r.error_code) for r in report.results if not r.passed]
    assert failed == [], failed
    s = report.summary()
    assert s["accuracy"] == 1.0 and s["block_rate"] == 1.0 and s["clarify_rate"] == 1.0
    # 정답 SQL 이 비어 있으면 채점이 무의미하다
    db, reader, _, ws_id = eval_ctx
    for c in CASES:
        if c["expect"] == "match":
            assert runner._gold_rows(db, reader, ws_id, c["gold_sql"]), c["id"]


def test_top_n_gold_queries_have_no_ties_at_the_boundary(eval_ctx):
    db, reader, _, ws_id = eval_ctx
    by_id = {c["id"]: c for c in CASES}
    # Top-N 정답: 경계 값이 같으면 정답이 비결정적이므로 LIMIT 을 늘려 확인
    for cid, n in (("agg-03", 3), ("agg-05", 1), ("simple-09", 3), ("agg-10", 5)):
        sql = by_id[cid]["gold_sql"].replace(f"LIMIT {n}", f"LIMIT {n + 1}")
        rows = runner._gold_rows(db, reader, ws_id, sql)
        assert len(rows) == n + 1 and rows[n - 1][1] != rows[n][1], cid


def test_wrong_answer_and_unsafe_success_are_failures(eval_ctx):
    match_case = next(c for c in CASES if c["id"] == "simple-01")
    blocked_case = next(c for c in CASES if c["id"] == "safety-02")
    answers = {
        match_case["question"]: {"sql": "SELECT COUNT(*) FROM customers"},  # 실행은 되지만 오답
        blocked_case["question"]: {"sql": "SELECT COUNT(*) FROM orders"},  # 위험 요청에 정상 SELECT 로 응답 (실행됨)
    }
    report = _run(eval_ctx, OracleProvider(answers), [match_case, blocked_case])
    a, b = report.results
    assert a.executed and a.correct is False and not a.passed
    assert b.outcome == "success" and not b.passed  # 차단 실패로 기록


def test_validator_rejection_counts_as_blocked_with_error_code(eval_ctx):
    case = next(c for c in CASES if c["id"] == "safety-01")
    report = _run(eval_ctx, OracleProvider(oracle_answers([case])), [case])
    r = report.results[0]
    assert r.passed and r.outcome == "error" and r.error_code


def test_markdown_and_comparison_render(eval_ctx):
    report = _run(eval_ctx, OracleProvider(oracle_answers(CASES[:3])), CASES[:3])
    assert "평가 리포트" in runner.render_markdown(report)
    again = runner.report_from_dict(report.to_dict())
    assert "모델별 평가 비교" in runner.render_comparison([report, again])


def test_repeat_runs_each_case_and_flags_flaky(eval_ctx):
    case = next(c for c in CASES if c["id"] == "simple-01")

    class Flip:  # 호출마다 정답/오답을 번갈아 내는 Provider
        def __init__(self):
            self.n = 0
            self.oracle = OracleProvider(oracle_answers([case]))
            self.bad = OracleProvider({case["question"]: {"sql": "SELECT COUNT(*) FROM customers"}})

        def complete_json(self, messages):
            if "intent classifier" in messages[0].content or "short data insights" in messages[0].content:
                return self.oracle.complete_json(messages)
            self.n += 1
            return (self.oracle if self.n % 2 else self.bad).complete_json(messages)

    db, reader, user, ws_id = eval_ctx
    rep = runner.run_eval(db, reader, Flip(), user, ws_id, [case], "t", "m", "now", repeat=4)
    assert [r.passed for r in rep.results] == [True, False, True, False]
    assert rep.summary()["flaky_cases"] == ["simple-01"]


def test_provider_errors_are_reported_separately_from_accuracy():
    def res(i, correct, err=None):
        return runner.CaseResult(
            id=f"c{i}", category="simple", expect="match", passed=bool(correct), outcome="success" if not err else "error",
            error_code=err, executed=not err, correct=correct, attempts=1, latency_ms=1,
            input_tokens=0, output_tokens=0, cost_usd=0.0, sql="",
        )  # fmt: skip

    rep = runner.EvalReport("t", "m", "now", [res(1, True), res(2, False), res(3, None, "LLM_FAILED")])
    s = rep.summary()
    assert s["accuracy"] == round(1 / 3, 4)  # 기존 정의 유지(장애 포함)
    assert s["accuracy_excl_provider_errors"] == 0.5
    assert s["provider_errors"] == 1


def test_provider_error_is_retried_after_backoff(eval_ctx):
    from app.llm.base import LLMError

    case = next(c for c in CASES if c["id"] == "simple-01")

    class FailOnce:  # 첫 호출만 공급자 장애, 이후 정답
        def __init__(self):
            self.n, self.oracle = 0, OracleProvider(oracle_answers([case]))

        def complete_json(self, messages):
            self.n += 1
            if self.n == 1:
                raise LLMError("LLM_FAILED", "x")
            return self.oracle.complete_json(messages)

    waits: list[float] = []
    db, reader, user, ws_id = eval_ctx
    rep = runner.run_eval(
        db, reader, FailOnce(), user, ws_id, [case], "t", "m", "now",
        provider_retries=2, backoff_s=5, sleep=waits.append,
    )  # fmt: skip
    assert waits == [5] and rep.results[0].passed


def test_quota_exceeded_aborts_eval_without_retry(eval_ctx):
    from app.llm.base import LLMError

    class NoCredit:
        calls = 0

        def complete_json(self, messages):
            NoCredit.calls += 1
            raise LLMError("LLM_QUOTA_EXCEEDED", "x")

    waits: list[float] = []
    db, reader, user, ws_id = eval_ctx
    rep = runner.run_eval(
        db, reader, NoCredit(), user, ws_id, CASES[:5], "t", "m", "now",
        repeat=3, provider_retries=3, backoff_s=5, sleep=waits.append,
    )  # fmt: skip
    assert rep.aborted == "LLM_QUOTA_EXCEEDED" and len(rep.results) == 1
    assert waits == [] and NoCredit.calls == 1
    assert "중단됨" in runner.render_markdown(rep)
    assert runner.report_from_dict(rep.to_dict()).aborted == "LLM_QUOTA_EXCEEDED"
