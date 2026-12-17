"""분석 기록 · 즐겨찾기 · 결과 재실행 · 내보내기 테스트."""

import csv
import io
import json
import uuid

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from app.llm import get_llm_provider
from app.llm.fake import RoutedFakeProvider
from app.main import app
from app.models.query_run import QueryRun
from app.models.user import User
from app.models.workspace import ROLE_VIEWER, WorkspaceMember

PW = "correct-horse-1"
SIMPLE = json.dumps({"intent": "simple", "clarification": None})
INSIGHT = json.dumps({"insight": "ok"})


def reply(sql):
    return json.dumps({"sql": sql, "explanation": "e", "clarification": None})


def signup(c, email="a@example.com"):
    assert c.post("/api/v1/auth/register", json={"email": email, "password": PW}).status_code == 201


@pytest.fixture
def provider():
    def install(*sqls):
        p = RoutedFakeProvider(list(sqls), SIMPLE, INSIGHT)
        app.dependency_overrides[get_llm_provider] = lambda: p

    yield install
    app.dependency_overrides.pop(get_llm_provider, None)


@pytest.fixture
def ws(client):
    signup(client)
    w = client.post("/api/v1/workspaces", json={"name": "WS"}).json()["id"]
    assert client.post(f"/api/v1/workspaces/{w}/data-sources/sample").status_code == 201
    return w


def make_run(client, ws, provider, sql="SELECT name, region_id FROM customers ORDER BY id"):
    provider(reply(sql))
    r = client.post(f"/api/v1/workspaces/{ws}/query", json={"question": "고객"})
    assert r.status_code == 200
    return r.json()["agent_run_id"]


def url(ws, rid="", tail=""):
    return f"/api/v1/workspaces/{ws}/analyses" + (f"/{rid}" if rid else "") + tail


# ---------- 기록 ----------


def test_list_get_and_favorite(client, ws, provider):
    rid = make_run(client, ws, provider)
    lst = client.get(url(ws)).json()
    assert lst["total"] == 1 and lst["items"][0]["id"] == rid and lst["items"][0]["row_count"] == 200
    assert client.get(url(ws, rid)).json()["sql"].upper().startswith("SELECT")
    assert client.get(url(ws) + "?favorite=true").json()["total"] == 0
    r = client.patch(url(ws, rid), json={"is_favorite": True})
    assert r.status_code == 200 and r.json()["is_favorite"] is True
    assert client.get(url(ws) + "?favorite=true").json()["total"] == 1


def test_list_pagination_and_order(client, ws, provider):
    ids = [make_run(client, ws, provider) for _ in range(3)]
    page = client.get(url(ws) + "?limit=2&offset=0").json()
    assert page["total"] == 3 and len(page["items"]) == 2 and page["items"][0]["id"] == ids[-1]
    assert client.get(url(ws) + "?limit=0").status_code == 422


def test_clarification_runs_have_no_sql_and_no_export(client, ws):
    p = RoutedFakeProvider([], json.dumps({"intent": "clarify", "clarification": "?"}), INSIGHT)
    app.dependency_overrides[get_llm_provider] = lambda: p
    try:
        rid = client.post(f"/api/v1/workspaces/{ws}/query", json={"question": "q"}).json()["agent_run_id"]
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)
    assert client.get(url(ws, rid)).json()["status"] == "clarification"
    assert client.get(url(ws, rid, "/export")).status_code == 409


# ---------- 권한 ----------


def test_requires_login(client, ws, provider, client_factory):
    rid = make_run(client, ws, provider)
    anon = client_factory()
    for path in (url(ws), url(ws, rid), url(ws, rid, "/result"), url(ws, rid, "/export")):
        assert anon.get(path).status_code == 401


def test_non_member_gets_404_everywhere(client, ws, provider, client_factory):
    rid = make_run(client, ws, provider)
    other = client_factory()
    signup(other, "b@example.com")
    for path in (url(ws), url(ws, rid), url(ws, rid, "/result"), url(ws, rid, "/export")):
        assert other.get(path).status_code == 404
    assert other.patch(url(ws, rid), json={"is_favorite": True}).status_code == 404


def test_other_workspace_run_id_is_404(client, ws, provider):
    rid = make_run(client, ws, provider)
    w2 = client.post("/api/v1/workspaces", json={"name": "W2"}).json()["id"]
    assert client.get(url(w2, rid)).status_code == 404
    assert client.get(url(w2, rid, "/export")).status_code == 404


def test_viewer_can_read_but_not_favorite(client, ws, provider, client_factory, db_session):
    rid = make_run(client, ws, provider)
    v = client_factory()
    signup(v, "v@example.com")
    uid = db_session.scalar(select(User.id).where(User.email == "v@example.com"))
    db_session.add(WorkspaceMember(workspace_id=uuid.UUID(ws), user_id=uid, role=ROLE_VIEWER))
    db_session.commit()
    assert v.get(url(ws)).json()["total"] == 1
    assert v.get(url(ws, rid, "/result")).status_code == 200
    assert v.patch(url(ws, rid), json={"is_favorite": True}).status_code == 403


def test_favorite_body_validation(client, ws, provider):
    rid = make_run(client, ws, provider)
    assert client.patch(url(ws, rid), json={"is_favorite": "maybe"}).status_code == 422
    assert client.get(url(ws, "not-a-uuid")).status_code == 422


# ---------- 결과 재실행 ----------


def test_result_reruns_saved_sql_through_validator(client, ws, provider, db_session):
    rid = make_run(client, ws, provider)
    before = len(list(db_session.scalars(select(QueryRun))))
    r = client.get(url(ws, rid, "/result")).json()
    assert r["columns"] == ["name", "region_id"] and len(r["rows"]) == 200
    assert r["chart_spec"]["type"] == "table"  # 200행 > 범주 상한(50) → 표
    assert len(list(db_session.scalars(select(QueryRun)))) == before + 1  # 재실행도 감사 기록


def test_result_fails_when_data_source_deleted(client, ws, provider):
    rid = make_run(client, ws, provider)
    src = client.get(f"/api/v1/workspaces/{ws}/data-sources").json()[0]["id"]
    assert client.delete(f"/api/v1/workspaces/{ws}/data-sources/{src}").status_code == 204
    r = client.get(url(ws, rid, "/result"))
    assert r.status_code == 422  # 허용 목록에서 사라진 테이블은 검증기가 거부


# ---------- 내보내기 ----------


def test_export_csv(client, ws, provider):
    rid = make_run(client, ws, provider)
    r = client.get(url(ws, rid, "/export?format=csv"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == f'attachment; filename="analysis-{rid[:8]}.csv"'
    assert r.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0] == ["name", "region_id"] and len(rows) == 201 and rows[1][0] == "고객 0001"


def test_export_xlsx(client, ws, provider):
    rid = make_run(client, ws, provider, "SELECT id, signup_date FROM customers ORDER BY id")
    r = client.get(url(ws, rid, "/export?format=xlsx"))
    assert r.status_code == 200 and r.content[:2] == b"PK"
    sheet = load_workbook(io.BytesIO(r.content)).active
    assert [c.value for c in sheet[1]] == ["id", "signup_date"] and sheet.max_row == 201


def test_export_neutralizes_formulas(client, ws, provider, analytics_engine):
    from sqlalchemy import text

    from app.services.data_service import schema_name_for

    s = schema_name_for(uuid.UUID(ws))
    with analytics_engine.begin() as conn:
        conn.execute(text(f'UPDATE "{s}"."regions" SET name = \'=HYPERLINK("http://x")\' WHERE id = 1'))
    rid = make_run(client, ws, provider, "SELECT name FROM regions ORDER BY id")
    csv_text = client.get(url(ws, rid, "/export?format=csv")).content.decode("utf-8-sig")
    assert "'=HYPERLINK" in csv_text and "\n=HYPERLINK" not in csv_text
    sheet = load_workbook(io.BytesIO(client.get(url(ws, rid, "/export?format=xlsx")).content)).active
    cell = sheet.cell(row=2, column=1)
    assert cell.data_type == "s" and str(cell.value).startswith("'=")


def test_export_format_validation(client, ws, provider):
    rid = make_run(client, ws, provider)
    assert client.get(url(ws, rid, "/export?format=pdf")).status_code == 422
