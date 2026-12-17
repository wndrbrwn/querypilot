import io
import uuid
import zipfile

import openpyxl
import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.models.workspace import ROLE_VIEWER, WorkspaceMember
from app.services import tabular

PW = "correct-horse-1"


def signup(client, email):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201
    return r.json()


def make_ws(client, name="WS"):
    return client.post("/api/v1/workspaces", json={"name": name}).json()["id"]


def upload(client, ws_id, filename, content: bytes):
    return client.post(
        f"/api/v1/workspaces/{ws_id}/data-sources/upload",
        params={"filename": filename},
        content=content,
        headers={"Content-Type": "application/octet-stream"},
    )


def preview(client, ws_id, table_id, limit=20):
    return client.get(f"/api/v1/workspaces/{ws_id}/tables/{table_id}/preview?limit={limit}").json()


@pytest.fixture
def ws(client):
    signup(client, "a@example.com")
    return make_ws(client)


def xlsx_bytes(sheets: dict[str, list[list]]) -> bytes:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        sheet = wb.create_sheet(name)
        for row in rows:
            sheet.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()


# ---------- 성공 경로 ----------


def test_csv_upload_infers_types_and_profiles(client, ws):
    csv = "id,Name,amount,joined\n1,Alice,10.5,2024-01-02\n2,Bob,,2024-02-03\n"
    r = upload(client, ws, "sales.csv", csv.encode())
    assert r.status_code == 201
    body = r.json()
    assert body["kind"] == "upload" and body["name"] == "sales.csv"
    (table,) = body["tables"]
    assert table["name"] == "sales" and table["row_count"] == 2
    cols = {c["name"]: c for c in table["columns"]}
    assert list(cols) == ["id", "name", "amount", "joined"]
    assert cols["id"]["data_type"] == "integer"
    assert cols["name"]["data_type"] == "text"
    assert cols["amount"]["data_type"] == "numeric" and cols["amount"]["null_ratio"] == 0.5
    assert cols["joined"]["data_type"] == "date"

    data = preview(client, ws, table["id"])
    assert data["rows"][0] == [1, "Alice", 10.5, "2024-01-02"]
    assert data["rows"][1][2] is None


def test_korean_headers_and_cp949_encoding(client, ws):
    raw = "이름,매출\n홍길동,100\n김철수,250\n".encode("cp949")
    r = upload(client, ws, "한글.csv", raw)
    assert r.status_code == 201
    (table,) = r.json()["tables"]
    assert [c["name"] for c in table["columns"]] == ["이름", "매출"]
    assert table["name"] == "한글"
    assert preview(client, ws, table["id"])["rows"][0] == ["홍길동", 100]


def test_semicolon_delimiter_and_duplicate_headers(client, ws):
    r = upload(client, ws, "d.csv", b"a;A;a b\n1;2;3\n")
    (table,) = r.json()["tables"]
    assert [c["name"] for c in table["columns"]] == ["a", "a_2", "a_b"]


def test_leading_zeros_preserved(client, ws):
    r = upload(client, ws, "zip.csv", b"zip,qty\n01234,5\n00999,7\n")
    (table,) = r.json()["tables"]
    cols = {c["name"]: c["data_type"] for c in table["columns"]}
    assert cols == {"zip": "text", "qty": "integer"}
    assert preview(client, ws, table["id"])["rows"][0][0] == "01234"


def test_formula_injection_is_neutralized(client, ws):
    csv = "note\n=cmd|' /C calc'!A0\n+82-10-1234-5678\n@SUM(1)\n"
    (table,) = upload(client, ws, "f.csv", csv.encode()).json()["tables"]
    rows = [r[0] for r in preview(client, ws, table["id"])["rows"]]
    assert rows == ["'=cmd|' /C calc'!A0", "+82-10-1234-5678", "'@SUM(1)"]


def test_value_based_sensitive_detection(client, ws):
    csv = "contact,city\na@b.com,Seoul\nc@d.org,Busan\ne@f.io,Daegu\n"
    (table,) = upload(client, ws, "c.csv", csv.encode()).json()["tables"]
    cols = {c["name"]: c["is_sensitive"] for c in table["columns"]}
    assert cols == {"contact": True, "city": False}


def test_xlsx_multiple_sheets(client, ws):
    data = xlsx_bytes(
        {"Orders": [["id", "total"], [1, 10.5], [2, 20]], "Notes": [["memo"], ["hello"]]}
    )
    r = upload(client, ws, "book.xlsx", data)
    assert r.status_code == 201
    tables = {t["name"]: t for t in r.json()["tables"]}
    assert set(tables) == {"book_Orders", "book_Notes"}
    assert tables["book_Orders"]["row_count"] == 2
    types = {c["name"]: c["data_type"] for c in tables["book_Orders"]["columns"]}
    assert types == {"id": "integer", "total": "numeric"}


def test_same_filename_twice_gets_unique_names(client, ws, analytics_engine):
    for _ in range(2):
        assert upload(client, ws, "sales.csv", b"a\n1\n").status_code == 201
    sources = client.get(f"/api/v1/workspaces/{ws}/data-sources").json()
    assert sorted(s["name"] for s in sources) == ["sales.csv", "sales.csv (2)"]
    schema = f"ws_{uuid.UUID(ws).hex}"
    with analytics_engine.connect() as conn:
        names = set(
            conn.scalars(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema = :s"),
                {"s": schema},
            )
        )
    assert names == {"sales", "sales_2"}


def test_filename_path_is_stripped(client, ws):
    r = upload(client, ws, "../../etc/passwd.csv", b"a\n1\n")
    assert r.status_code == 201 and r.json()["name"] == "passwd.csv"


def test_upload_name_colliding_with_sample_table(client, ws):
    assert client.post(f"/api/v1/workspaces/{ws}/data-sources/sample").status_code == 201
    r = upload(client, ws, "orders.csv", b"a\n1\n")
    assert r.status_code == 201
    assert r.json()["tables"][0]["name"] == "orders"  # 표시 이름은 그대로, 물리 이름만 orders_2


# ---------- 거부 경로 ----------


@pytest.mark.parametrize("name", ["a.txt", "a.exe", "a.xls", "a", "a.csv.exe", "a.json"])
def test_unsupported_extensions(client, ws, name):
    r = upload(client, ws, name, b"a\n1\n")
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_xlsm_rejected(client, ws):
    r = upload(client, ws, "macro.xlsm", xlsx_bytes({"S": [["a"], [1]]}))
    assert r.status_code == 415 and r.json()["error"]["code"] == "MACRO_FILE_NOT_ALLOWED"


def test_xlsx_containing_vba_project_rejected(client, ws):
    data = zip_bytes(
        {
            "[Content_Types].xml": b"<Types/>",
            "xl/workbook.xml": b"<workbook/>",
            "xl/vbaProject.bin": b"\x00\x01",
        }
    )
    r = upload(client, ws, "sneaky.xlsx", data)
    assert r.status_code == 415 and r.json()["error"]["code"] == "MACRO_FILE_NOT_ALLOWED"


@pytest.mark.parametrize(
    "name,content",
    [
        ("fake.csv", b"PK\x03\x04restofzip"),
        ("fake.csv", b"MZ\x90\x00binary"),
        ("fake.csv", b"%PDF-1.7 ..."),
        ("fake.csv", b"a,b\n1,\x00\x00\n"),
        ("fake.xlsx", b"id,name\n1,x\n"),
        ("fake.xlsx", zip_bytes({"hello.txt": b"hi"})),
    ],
)
def test_content_must_match_extension(client, ws, name, content):
    r = upload(client, ws, name, content)
    assert r.status_code == 415 and r.json()["error"]["code"] == "FILE_CONTENT_MISMATCH"


def test_empty_file(client, ws):
    r = upload(client, ws, "e.csv", b"")
    assert r.status_code == 422 and r.json()["error"]["code"] == "EMPTY_FILE"
    assert upload(client, ws, "h.csv", b"a,b\n").status_code == 422  # 헤더만 있는 파일


def test_too_large_body(client, ws, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 100)
    r = upload(client, ws, "big.csv", b"a\n" + b"1\n" * 200)
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_too_many_columns_and_rows(client, ws, monkeypatch):
    header = ",".join(f"c{i}" for i in range(tabular.MAX_COLUMNS + 1))
    r = upload(client, ws, "wide.csv", (header + "\n" + ",".join("1" * (tabular.MAX_COLUMNS + 1)) + "\n").encode())
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOO_MANY_COLUMNS"

    monkeypatch.setattr(tabular, "MAX_ROWS", 5)
    r = upload(client, ws, "long.csv", b"a\n" + b"1\n" * 10)
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOO_MANY_ROWS"


def test_ragged_csv_is_a_parse_error_not_500(client, ws):
    r = upload(client, ws, "bad.csv", b'a,b\n1,2,3,4,5\n"unterminated,2\n')
    assert r.status_code in (201, 422)  # 서버 오류(500)만 아니면 된다


def test_missing_filename_param(client, ws):
    r = client.post(f"/api/v1/workspaces/{ws}/data-sources/upload", content=b"a\n1\n")
    assert r.status_code == 422


def test_failed_upload_leaves_no_data(client, ws, analytics_engine):
    upload(client, ws, "fake.csv", b"PK\x03\x04zzz")
    assert client.get(f"/api/v1/workspaces/{ws}/data-sources").json() == []


# ---------- 권한 ----------


def test_upload_requires_auth(client):
    r = upload(client, uuid.uuid4(), "a.csv", b"a\n1\n")
    assert r.status_code == 401


def test_upload_other_workspace_is_404(client_factory):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    signup(b, "b@example.com")
    ws_a = make_ws(a)
    r = upload(b, ws_a, "a.csv", b"a\n1\n")
    assert r.status_code == 404 and r.json()["error"]["code"] == "WORKSPACE_NOT_FOUND"


def test_viewer_cannot_upload_or_delete(client_factory, db_session):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    b_user = signup(b, "b@example.com")
    ws_id = make_ws(a)
    source_id = upload(a, ws_id, "a.csv", b"a\n1\n").json()["id"]
    db_session.add(
        WorkspaceMember(
            workspace_id=uuid.UUID(ws_id), user_id=uuid.UUID(b_user["id"]), role=ROLE_VIEWER
        )
    )
    db_session.commit()
    assert upload(b, ws_id, "b.csv", b"a\n1\n").status_code == 403
    assert b.delete(f"/api/v1/workspaces/{ws_id}/data-sources/{source_id}").status_code == 403


# ---------- 삭제 ----------


def test_delete_data_source_drops_tables(client, ws, analytics_engine):
    source_id = upload(client, ws, "a.csv", b"a\n1\n").json()["id"]
    r = client.delete(f"/api/v1/workspaces/{ws}/data-sources/{source_id}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/workspaces/{ws}/data-sources").json() == []
    schema = f"ws_{uuid.UUID(ws).hex}"
    with analytics_engine.connect() as conn:
        n = conn.scalar(
            text("SELECT count(*) FROM information_schema.tables WHERE table_schema = :s"),
            {"s": schema},
        )
    assert n == 0
    assert client.delete(f"/api/v1/workspaces/{ws}/data-sources/{source_id}").status_code == 404


def test_delete_sample_then_reload(client, ws):
    base = f"/api/v1/workspaces/{ws}/data-sources"
    source_id = client.post(f"{base}/sample").json()["id"]
    assert client.delete(f"{base}/{source_id}").status_code == 204
    assert client.post(f"{base}/sample").status_code == 201


def test_delete_other_workspace_source_is_404(client_factory):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    signup(b, "b@example.com")
    ws_a, ws_b = make_ws(a), make_ws(b)
    source_id = upload(a, ws_a, "a.csv", b"a\n1\n").json()["id"]
    assert b.delete(f"/api/v1/workspaces/{ws_a}/data-sources/{source_id}").status_code == 404
    assert b.delete(f"/api/v1/workspaces/{ws_b}/data-sources/{source_id}").status_code == 404
    assert len(a.get(f"/api/v1/workspaces/{ws_a}/data-sources").json()) == 1
