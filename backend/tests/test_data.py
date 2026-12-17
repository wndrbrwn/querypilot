import uuid

from sqlalchemy import text

from app.models.workspace import ROLE_VIEWER, WorkspaceMember

PW = "correct-horse-1"


def signup(client, email):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201
    return r.json()


def make_ws(client, name="WS"):
    return client.post("/api/v1/workspaces", json={"name": name}).json()["id"]


def load_sample(client, ws_id):
    return client.post(f"/api/v1/workspaces/{ws_id}/data-sources/sample")


def test_requires_auth(client):
    ws = uuid.uuid4()
    assert client.get(f"/api/v1/workspaces/{ws}/data-sources").status_code == 401
    assert load_sample(client, ws).status_code == 401


def test_load_sample_creates_tables_and_profile(client, analytics_engine):
    signup(client, "a@example.com")
    ws_id = make_ws(client)
    r = load_sample(client, ws_id)
    assert r.status_code == 201
    body = r.json()
    assert body["kind"] == "sample"
    tables = {t["name"]: t for t in body["tables"]}
    assert set(tables) == {"regions", "customers", "products", "orders", "order_items"}
    assert tables["orders"]["row_count"] == 1500

    cols = {c["name"]: c for c in tables["customers"]["columns"]}
    assert cols["email"]["is_sensitive"] is True
    assert cols["id"]["is_sensitive"] is False
    assert cols["id"]["data_type"] == "integer"
    assert cols["id"]["distinct_count"] == 200
    assert cols["id"]["null_ratio"] == 0.0

    schema = f"ws_{uuid.UUID(ws_id).hex}"
    with analytics_engine.connect() as conn:
        n = conn.scalar(
            text("SELECT count(*) FROM information_schema.tables WHERE table_schema = :s"),
            {"s": schema},
        )
    assert n == 5


def test_load_sample_twice_is_409(client):
    signup(client, "a@example.com")
    ws_id = make_ws(client)
    assert load_sample(client, ws_id).status_code == 201
    r = load_sample(client, ws_id)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "SAMPLE_ALREADY_LOADED"


def test_list_data_sources(client):
    signup(client, "a@example.com")
    ws_id = make_ws(client)
    assert client.get(f"/api/v1/workspaces/{ws_id}/data-sources").json() == []
    load_sample(client, ws_id)
    listed = client.get(f"/api/v1/workspaces/{ws_id}/data-sources").json()
    assert len(listed) == 1 and len(listed[0]["tables"]) == 5


def test_workspaces_are_isolated(client_factory):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    signup(b, "b@example.com")
    ws_a = make_ws(a, "A")
    ws_b = make_ws(b, "B")
    load_sample(a, ws_a)

    assert load_sample(b, ws_a).status_code == 404
    assert b.get(f"/api/v1/workspaces/{ws_a}/data-sources").status_code == 404

    table_id = a.get(f"/api/v1/workspaces/{ws_a}/data-sources").json()[0]["tables"][0]["id"]
    assert b.get(f"/api/v1/workspaces/{ws_a}/tables/{table_id}/preview").status_code == 404
    # 내 Workspace 경로에 남의 table_id 를 넣어도 404
    r = b.get(f"/api/v1/workspaces/{ws_b}/tables/{table_id}/preview")
    assert r.status_code == 404 and r.json()["error"]["code"] == "TABLE_NOT_FOUND"
    assert b.get(f"/api/v1/workspaces/{ws_b}/data-sources").json() == []


def test_viewer_cannot_load_sample(client_factory, db_session):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    b_user = signup(b, "b@example.com")
    ws_id = make_ws(a)
    db_session.add(
        WorkspaceMember(
            workspace_id=uuid.UUID(ws_id), user_id=uuid.UUID(b_user["id"]), role=ROLE_VIEWER
        )
    )
    db_session.commit()
    r = load_sample(b, ws_id)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
    # 조회는 가능
    assert b.get(f"/api/v1/workspaces/{ws_id}/data-sources").status_code == 200


def test_preview(client):
    signup(client, "a@example.com")
    ws_id = make_ws(client)
    load_sample(client, ws_id)
    tables = client.get(f"/api/v1/workspaces/{ws_id}/data-sources").json()[0]["tables"]
    orders = next(t for t in tables if t["name"] == "orders")

    r = client.get(f"/api/v1/workspaces/{ws_id}/tables/{orders['id']}/preview?limit=5")
    assert r.status_code == 200
    body = r.json()
    assert body["columns"] == ["id", "customer_id", "order_date", "status"]
    assert len(body["rows"]) == 5

    products = next(t for t in tables if t["name"] == "products")
    body = client.get(f"/api/v1/workspaces/{ws_id}/tables/{products['id']}/preview").json()
    assert isinstance(body["rows"][0][3], float)  # numeric -> JSON number


def test_preview_limit_validation(client):
    signup(client, "a@example.com")
    ws_id = make_ws(client)
    load_sample(client, ws_id)
    table_id = client.get(f"/api/v1/workspaces/{ws_id}/data-sources").json()[0]["tables"][0]["id"]
    base = f"/api/v1/workspaces/{ws_id}/tables/{table_id}/preview"
    assert client.get(f"{base}?limit=0").status_code == 422
    assert client.get(f"{base}?limit=101").status_code == 422
    assert client.get(f"/api/v1/workspaces/{ws_id}/tables/{uuid.uuid4()}/preview").status_code == 404
