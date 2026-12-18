"""대시보드 · 보고서 테스트 (권한 / 격리 / 주입 방어 / 재실행)."""

import json
import re
import uuid

import pytest
from sqlalchemy import select, text

from app.llm import get_llm_provider
from app.llm.fake import RoutedFakeProvider
from app.main import app
from app.models.user import User
from app.models.workspace import ROLE_VIEWER, WorkspaceMember
from app.services.data_service import schema_name_for

PW = "correct-horse-1"
SIMPLE = json.dumps({"intent": "simple", "clarification": None})


def signup(c, email="a@example.com"):
    assert c.post("/api/v1/auth/register", json={"email": email, "password": PW}).status_code == 201


def make_run(client, ws, sql="SELECT name, region_id FROM customers ORDER BY id", question="고객", insight="ok"):
    p = RoutedFakeProvider(
        [json.dumps({"sql": sql, "explanation": "e", "clarification": None})],
        SIMPLE, json.dumps({"insight": insight}),
    )  # fmt: skip
    app.dependency_overrides[get_llm_provider] = lambda: p
    try:
        r = client.post(f"/api/v1/workspaces/{ws}/query", json={"question": question})
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)
    assert r.status_code == 200
    return r.json()["agent_run_id"]


@pytest.fixture
def ws(client):
    signup(client)
    w = client.post("/api/v1/workspaces", json={"name": "WS"}).json()["id"]
    assert client.post(f"/api/v1/workspaces/{w}/data-sources/sample").status_code == 201
    return w


def D(ws, tail=""):
    return f"/api/v1/workspaces/{ws}/dashboards{tail}"


def R(ws, tail=""):
    return f"/api/v1/workspaces/{ws}/reports{tail}"


def add_viewer(client_factory, db_session, ws, email="v@example.com"):
    v = client_factory()
    signup(v, email)
    uid = db_session.scalar(select(User.id).where(User.email == email))
    db_session.add(WorkspaceMember(workspace_id=uuid.UUID(ws), user_id=uid, role=ROLE_VIEWER))
    db_session.commit()
    return v


# ---------- 대시보드 ----------


def test_dashboard_flow(client, ws):
    rid = make_run(client, ws, "SELECT region_id, count(*) AS n FROM customers GROUP BY region_id ORDER BY 1")
    d = client.post(D(ws), json={"name": "  매출  "})
    assert d.status_code == 201 and d.json()["name"] == "매출" and d.json()["item_count"] == 0
    did = d.json()["id"]
    item = client.post(D(ws, f"/{did}/items"), json={"analysis_id": rid})
    assert item.status_code == 201 and item.json()["position"] == 1
    detail = client.get(D(ws, f"/{did}")).json()
    assert detail["items"][0]["analysis"]["id"] == rid
    res = client.get(D(ws, f"/{did}/items/{item.json()['id']}/result")).json()
    assert res["columns"] == ["region_id", "n"] and res["rows"]
    assert client.get(D(ws)).json()[0]["item_count"] == 1
    assert client.delete(D(ws, f"/{did}/items/{item.json()['id']}")).status_code == 204
    assert client.delete(D(ws, f"/{did}")).status_code == 204
    assert client.get(D(ws, f"/{did}")).status_code == 404


def test_dashboard_item_rules(client, ws):
    rid = make_run(client, ws)
    did = client.post(D(ws), json={"name": "d"}).json()["id"]
    assert client.post(D(ws, f"/{did}/items"), json={"analysis_id": rid}).status_code == 201
    r = client.post(D(ws, f"/{did}/items"), json={"analysis_id": rid})
    assert r.status_code == 409 and r.json()["error"]["code"] == "ITEM_EXISTS"
    assert client.post(D(ws, f"/{did}/items"), json={"analysis_id": str(uuid.uuid4())}).status_code == 404
    assert client.post(D(ws, f"/{did}/items"), json={"analysis_id": "x"}).status_code == 422


def test_dashboard_card_limit(client, ws):
    did = client.post(D(ws), json={"name": "d"}).json()["id"]
    for _ in range(12):
        assert client.post(D(ws, f"/{did}/items"), json={"analysis_id": make_run(client, ws)}).status_code == 201
    r = client.post(D(ws, f"/{did}/items"), json={"analysis_id": make_run(client, ws)})
    assert r.status_code == 409 and r.json()["error"]["code"] == "DASHBOARD_FULL"


def test_clarification_analysis_cannot_be_added(client, ws):
    p = RoutedFakeProvider([], json.dumps({"intent": "clarify", "clarification": "?"}), "{}")
    app.dependency_overrides[get_llm_provider] = lambda: p
    try:
        rid = client.post(f"/api/v1/workspaces/{ws}/query", json={"question": "q"}).json()["agent_run_id"]
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)
    did = client.post(D(ws), json={"name": "d"}).json()["id"]
    assert client.post(D(ws, f"/{did}/items"), json={"analysis_id": rid}).status_code == 409


def test_cannot_add_other_workspace_analysis(client, ws):
    rid = make_run(client, ws)
    w2 = client.post("/api/v1/workspaces", json={"name": "W2"}).json()["id"]
    d2 = client.post(D(w2), json={"name": "d"}).json()["id"]
    assert client.post(D(w2, f"/{d2}/items"), json={"analysis_id": rid}).status_code == 404
    assert client.get(D(ws, f"/{d2}")).status_code == 404  # 다른 Workspace 의 대시보드


def test_card_result_error_when_source_deleted(client, ws):
    rid = make_run(client, ws)
    did = client.post(D(ws), json={"name": "d"}).json()["id"]
    iid = client.post(D(ws, f"/{did}/items"), json={"analysis_id": rid}).json()["id"]
    src = client.get(f"/api/v1/workspaces/{ws}/data-sources").json()[0]["id"]
    client.delete(f"/api/v1/workspaces/{ws}/data-sources/{src}")
    assert client.get(D(ws, f"/{did}")).status_code == 200  # 대시보드 자체는 열림
    assert client.get(D(ws, f"/{did}/items/{iid}/result")).status_code == 422  # 카드만 오류


def test_dashboard_permissions(client, ws, client_factory, db_session):
    rid = make_run(client, ws)
    did = client.post(D(ws), json={"name": "d"}).json()["id"]
    anon, other = client_factory(), client_factory()
    signup(other, "b@example.com")
    viewer = add_viewer(client_factory, db_session, ws)
    for path in (D(ws), D(ws, f"/{did}")):
        assert anon.get(path).status_code == 401
        assert other.get(path).status_code == 404
        assert viewer.get(path).status_code == 200
    assert anon.post(D(ws), json={"name": "x"}).status_code == 401
    assert other.post(D(ws), json={"name": "x"}).status_code == 404
    assert viewer.post(D(ws), json={"name": "x"}).status_code == 403
    assert viewer.post(D(ws, f"/{did}/items"), json={"analysis_id": rid}).status_code == 403
    assert viewer.delete(D(ws, f"/{did}")).status_code == 403
    assert client.post(D(ws), json={"name": " "}).status_code == 422
    assert client.post(D(ws), json={"name": "x" * 101}).status_code == 422


# ---------- 보고서 ----------


def test_report_create_and_export_md_html(client, ws):
    r1 = make_run(client, ws, question="고객 목록", insight="고객이 200명입니다.")
    r2 = make_run(client, ws, "SELECT count(*) AS n FROM orders", question="주문 수")
    rep = client.post(R(ws), json={"title": "월간 보고", "analysis_ids": [r1, r2, r1]})
    assert rep.status_code == 201 and rep.json()["item_count"] == 2  # 중복 제거
    rid = rep.json()["id"]
    assert [i["id"] for i in client.get(R(ws, f"/{rid}")).json()["items"]] == [r1, r2]

    md = client.get(R(ws, f"/{rid}/export?format=md"))
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert md.headers["content-disposition"] == f'attachment; filename="report-{rid[:8]}.md"'
    body = md.text
    assert "# 월간 보고" in body and "## 1. 고객 목록" in body and "## 2. 주문 수" in body
    assert "200명" in body and "200행 중 상위 20행" in body and "```sql" in body
    assert "\\| 1500 \\|" not in body and "| 1500 |" in body

    html = client.get(R(ws, f"/{rid}/export?format=html"))
    assert html.headers["content-type"].startswith("text/html")
    assert "default-src 'none'" in html.headers["content-security-policy"]
    assert html.headers["x-content-type-options"] == "nosniff"
    assert "<h1>월간 보고</h1>" in html.text and "<table>" in html.text and "<script" not in html.text


def test_report_masks_sensitive_columns(client, ws):
    rid = make_run(client, ws, "SELECT email, name FROM customers ORDER BY id")
    rep = client.post(R(ws), json={"title": "t", "analysis_ids": [rid]}).json()["id"]
    for fmt in ("md", "html"):
        body = client.get(R(ws, f"/{rep}/export?format={fmt}")).text
        assert "customer0001" not in body and ("***" in body or "\\*\\*\\*" in body)
        assert "고객 0001" in body


def test_report_injection_is_escaped(client, ws, analytics_engine):
    evil = "<script>alert(1)</script>|x|\n# 가짜 제목 [링크](http://evil)"
    s = schema_name_for(uuid.UUID(ws))
    with analytics_engine.begin() as conn:
        conn.execute(text(f'UPDATE "{s}"."regions" SET name = :n WHERE id = 1'), {"n": evil})
    rid = make_run(
        client, ws, "SELECT name FROM regions ORDER BY id", question="<img src=x onerror=alert(1)>", insight="<b>hi</b>"
    )
    rep = client.post(R(ws), json={"title": "<script>t</script>", "analysis_ids": [rid]}).json()["id"]
    html = client.get(R(ws, f"/{rep}/export?format=html")).text
    assert "<script" not in html and "<img" not in html and "<b>" not in html
    assert "&lt;script&gt;" in html
    md = client.get(R(ws, f"/{rep}/export?format=md")).text
    assert re.search(r"(?<!\\)<", md) is None  # 모든 < 가 백슬래시로 이스케이프됨
    assert "\n# 가짜 제목" not in md and "[링크](http" not in md  # 줄바꿈·링크 구문 무력화
    assert "\\<script\\>" in md


def test_report_fence_cannot_be_broken_by_sql(client, ws):
    rid = make_run(client, ws, "SELECT '```' AS x FROM regions LIMIT 2 -- ```")
    rep = client.post(R(ws), json={"title": "t", "analysis_ids": [rid]}).json()["id"]
    md = client.get(R(ws, f"/{rep}/export?format=md")).text
    assert "````sql" in md  # 내부 ``` 보다 긴 펜스


def test_report_section_error_when_source_deleted(client, ws):
    rid = make_run(client, ws)
    rep = client.post(R(ws), json={"title": "t", "analysis_ids": [rid]}).json()["id"]
    src = client.get(f"/api/v1/workspaces/{ws}/data-sources").json()[0]["id"]
    client.delete(f"/api/v1/workspaces/{ws}/data-sources/{src}")
    r = client.get(R(ws, f"/{rep}/export?format=md"))
    assert r.status_code == 200 and "결과를 불러오지 못했습니다" in r.text


def test_report_validation_and_isolation(client, ws):
    rid = make_run(client, ws)
    assert client.post(R(ws), json={"title": "t", "analysis_ids": []}).status_code == 422
    assert client.post(R(ws), json={"title": "t", "analysis_ids": [rid] * 1 + [str(uuid.uuid4())]}).status_code == 404
    assert client.post(R(ws), json={"title": "", "analysis_ids": [rid]}).status_code == 422
    assert (
        client.post(R(ws), json={"title": "t", "analysis_ids": [str(uuid.uuid4()) for _ in range(21)]}).status_code
        == 422
    )
    w2 = client.post("/api/v1/workspaces", json={"name": "W2"}).json()["id"]
    assert client.post(R(w2), json={"title": "t", "analysis_ids": [rid]}).status_code == 404
    good = client.post(R(ws), json={"title": "t", "analysis_ids": [rid]}).json()["id"]
    assert client.get(R(w2, f"/{good}")).status_code == 404
    assert client.get(R(ws, f"/{good}/export?format=pdf")).status_code == 422


def test_report_permissions(client, ws, client_factory, db_session):
    rid = make_run(client, ws)
    rep = client.post(R(ws), json={"title": "t", "analysis_ids": [rid]}).json()["id"]
    anon, other = client_factory(), client_factory()
    signup(other, "b@example.com")
    viewer = add_viewer(client_factory, db_session, ws)
    for path in (R(ws), R(ws, f"/{rep}"), R(ws, f"/{rep}/export?format=md")):
        assert anon.get(path).status_code == 401
        assert other.get(path).status_code == 404
        assert viewer.get(path).status_code == 200
    body = {"title": "x", "analysis_ids": [rid]}
    assert anon.post(R(ws), json=body).status_code == 401
    assert other.post(R(ws), json=body).status_code == 404
    assert viewer.post(R(ws), json=body).status_code == 403
    assert viewer.delete(R(ws, f"/{rep}")).status_code == 403
    assert client.delete(R(ws, f"/{rep}")).status_code == 204
    assert client.get(R(ws, f"/{rep}")).status_code == 404
