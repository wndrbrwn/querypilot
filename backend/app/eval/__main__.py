"""평가 CLI.

  python -m app.eval run --provider oracle            # 하네스 점검(비용 0, 항상 같은 결과)
  python -m app.eval run --provider llm --label gpt4o # 실제 모델 호출(LLM_* 설정, 비용 발생)
  python -m app.eval compare eval_reports/a.json eval_reports/b.json

평가는 전용 사용자·Workspace(`__eval__`)에서 실행합니다. 개발 DB 에 이 계정이 남습니다.
"""

import argparse
import json
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import get_settings
from app.db.session import get_analytics_engine, get_reader_engine, get_session_factory
from app.eval.oracle import OracleProvider
from app.eval.runner import (
    load_dataset,
    render_comparison,
    render_markdown,
    report_from_dict,
    run_eval,
)  # fmt: skip
from app.repositories import user_repository
from app.services import auth_service, data_service, workspace_service

EVAL_EMAIL = "eval-bot@example.com"
EVAL_WORKSPACE = "__eval__"


def _setup(db):
    user = user_repository.get_by_email(db, EVAL_EMAIL)
    if user is None:
        user = auth_service.register(db, EVAL_EMAIL, secrets.token_urlsafe(24))  # 로그인 용도 아님
    ws = next((w for w, _ in workspace_service.list_workspaces(db, user) if w.name == EVAL_WORKSPACE), None)
    if ws is None:
        ws, _ = workspace_service.create_workspace(db, user, EVAL_WORKSPACE)
        db.commit()
    if not data_service.list_data_sources(db, user, ws.id):
        data_service.load_sample(db, get_analytics_engine(), user, ws.id)
    return user, ws.id


def _cmd_run(args) -> int:
    cases = load_dataset()
    if args.only:
        cases = [c for c in cases if c["category"] in args.only or c["id"] in args.only]
    settings = get_settings()
    settings.llm_daily_token_limit = 0  # 평가 전용 계정이므로 일일 상한을 적용하지 않는다
    if args.provider == "oracle":
        answers = {
            c["question"]: {
                "sql": c.get("gold_sql") or c.get("oracle_sql"),
                "clarification": c.get("oracle_clarification"),
            }
            for c in cases
        }
        provider, model = OracleProvider(answers), "oracle"
    else:
        from app.llm import get_llm_provider

        provider, model = get_llm_provider(), settings.llm_model
    db = get_session_factory()()
    try:
        user, ws_id = _setup(db)
        report = run_eval(
            db, get_reader_engine(), provider, user, ws_id, cases,
            label=args.label or args.provider, model=model,
            repeat=args.repeat,
            provider_retries=args.provider_retries, backoff_s=args.backoff,
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )  # fmt: skip
    finally:
        db.close()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{report.label}-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    (out / f"{stem}.json").write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    md = render_markdown(report)
    (out / f"{stem}.md").write_text(md, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print(md)
    print(f"저장: {out / stem}.json / .md")
    return 0


def _cmd_compare(args) -> int:
    reports = [report_from_dict(json.loads(Path(p).read_text(encoding="utf-8"))) for p in args.files]
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print(render_comparison(reports))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m app.eval")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--provider", choices=["oracle", "llm"], default="oracle")
    r.add_argument("--label")
    r.add_argument("--repeat", type=int, default=1, help="케이스 반복 횟수(비결정적 모델의 편차 확인)")
    r.add_argument("--provider-retries", type=int, default=3, help="공급자 장애 시 같은 케이스 재시도 횟수")
    r.add_argument("--backoff", type=float, default=15.0, help="재시도 대기(초), 매번 2배")
    r.add_argument("--only", nargs="*", help="카테고리 또는 case id")
    r.add_argument("--out", default="eval_reports")
    r.set_defaults(fn=_cmd_run)
    c = sub.add_parser("compare")
    c.add_argument("files", nargs="+")
    c.set_defaults(fn=_cmd_compare)
    args = p.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
