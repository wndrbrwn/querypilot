"""보고서 렌더러(마크다운/HTML). 사용자·LLM 유래 문자열은 전부 이스케이프하며 스크립트를 넣지 않는다."""

import html
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

ROW_LIMIT = 20


@dataclass(frozen=True)
class Section:
    question: str
    sql: str | None
    insight: str | None
    columns: list[str]
    rows: list[list[Any]]  # 이미 마스킹·절단된 값
    total_rows: int
    truncated: bool
    error: str | None


@dataclass(frozen=True)
class ReportDoc:
    title: str
    created_at: datetime
    sections: list[Section]


_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+\-.!|~&$])")


def md_escape(v: Any) -> str:
    s = "NULL" if v is None else str(v)
    s = " ".join(s.split())  # 줄바꿈·탭 제거 (표·제목 구조 보존)
    return _MD_SPECIAL.sub(r"\\\1", s)


def _fence(sql: str) -> str:
    longest = max((len(m) for m in re.findall(r"`+", sql)), default=0)
    return "`" * max(3, longest + 1)


def render_md(doc: ReportDoc) -> str:
    out = [f"# {md_escape(doc.title)}", "", f"_{doc.created_at.strftime('%Y-%m-%d %H:%M')} UTC_", ""]
    for n, s in enumerate(doc.sections, 1):
        out += [f"## {n}. {md_escape(s.question)}", ""]
        if s.error:
            out += [f"> 결과를 불러오지 못했습니다 ({md_escape(s.error)})", ""]
        if s.insight:
            out += [md_escape(s.insight), ""]
        if s.sql:
            f = _fence(s.sql)
            out += [f + "sql", s.sql, f, ""]
        if s.columns and not s.error:
            out += ["| " + " | ".join(md_escape(c) for c in s.columns) + " |",
                    "|" + "---|" * len(s.columns)]  # fmt: skip
            out += ["| " + " | ".join(md_escape(v) for v in r) + " |" for r in s.rows]
            note = f"{s.total_rows}행 중 상위 {len(s.rows)}행" if s.total_rows > len(s.rows) else f"{s.total_rows}행"
            out += ["", f"_{note}{' (조회 행 수 제한으로 일부만 포함)' if s.truncated else ''}_", ""]
    return "\n".join(out) + "\n"


_CSS = (
    "body{font:14px/1.6 system-ui,'Malgun Gothic',sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1b1c20}"
    "table{border-collapse:collapse;width:100%;margin:.5rem 0}th,td{border:1px solid #d5d7dc;padding:4px 8px;text-align:left;font-size:13px}"
    "th{background:#f1f2f4}pre{background:#f6f7f8;padding:10px;overflow-x:auto;border-radius:4px}"
    ".err{color:#b3261e}.note{color:#6b6f78;font-size:12px}"
)


def render_html(doc: ReportDoc) -> str:
    e = html.escape
    p = [
        '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">',
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">",
        f"<title>{e(doc.title)}</title><style>{_CSS}</style></head><body>",
        f'<h1>{e(doc.title)}</h1><p class="note">{doc.created_at.strftime("%Y-%m-%d %H:%M")} UTC</p>',
    ]
    for n, s in enumerate(doc.sections, 1):
        p.append(f"<h2>{n}. {e(s.question)}</h2>")
        if s.error:
            p.append(f'<p class="err">결과를 불러오지 못했습니다 ({e(s.error)})</p>')
        if s.insight:
            p.append(f"<p>{e(s.insight)}</p>")
        if s.sql:
            p.append(f"<pre>{e(s.sql)}</pre>")
        if s.columns and not s.error:
            p.append("<table><thead><tr>" + "".join(f"<th>{e(c)}</th>" for c in s.columns) + "</tr></thead><tbody>")
            for r in s.rows:
                p.append("<tr>" + "".join(f"<td>{e('NULL' if v is None else str(v))}</td>" for v in r) + "</tr>")
            note = f"{s.total_rows}행 중 상위 {len(s.rows)}행" if s.total_rows > len(s.rows) else f"{s.total_rows}행"
            p.append(
                f'</tbody></table><p class="note">{note}{" (조회 행 수 제한으로 일부만 포함)" if s.truncated else ""}</p>'
            )
    p.append("</body></html>")
    return "".join(p)
