import uuid

from app.models.workspace import ROLE_VIEWER, WorkspaceMember

PW = "correct-horse-1"


def signup(client, email):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201
    return r.json()


def test_requires_auth(client):
    assert client.get("/api/v1/workspaces").status_code == 401
    assert client.post("/api/v1/workspaces", json={"name": "x"}).status_code == 401


def test_create_and_list(client):
    signup(client, "a@example.com")
    r = client.post("/api/v1/workspaces", json={"name": "  Sales  "})
    assert r.status_code == 201
    assert r.json()["name"] == "Sales" and r.json()["role"] == "owner"
    listed = client.get("/api/v1/workspaces").json()
    assert [w["name"] for w in listed] == ["Sales"]


def test_name_validation(client):
    signup(client, "a@example.com")
    assert client.post("/api/v1/workspaces", json={"name": "   "}).status_code == 422
    assert client.post("/api/v1/workspaces", json={"name": "x" * 101}).status_code == 422


def test_other_users_workspace_is_404(client_factory):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    signup(b, "b@example.com")
    ws_id = a.post("/api/v1/workspaces", json={"name": "Private"}).json()["id"]
    for r in (
        b.get(f"/api/v1/workspaces/{ws_id}"),
        b.patch(f"/api/v1/workspaces/{ws_id}", json={"name": "hack"}),
    ):
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "WORKSPACE_NOT_FOUND"
    assert b.get("/api/v1/workspaces").json() == []


def test_owner_can_rename(client):
    signup(client, "a@example.com")
    ws_id = client.post("/api/v1/workspaces", json={"name": "Old"}).json()["id"]
    r = client.patch(f"/api/v1/workspaces/{ws_id}", json={"name": "New"})
    assert r.status_code == 200 and r.json()["name"] == "New"


def test_viewer_cannot_rename(client_factory, db_session):
    a, b = client_factory(), client_factory()
    signup(a, "a@example.com")
    b_user = signup(b, "b@example.com")
    ws_id = a.post("/api/v1/workspaces", json={"name": "Shared"}).json()["id"]
    db_session.add(
        WorkspaceMember(
            workspace_id=uuid.UUID(ws_id), user_id=uuid.UUID(b_user["id"]), role=ROLE_VIEWER
        )
    )
    db_session.commit()
    assert b.get(f"/api/v1/workspaces/{ws_id}").json()["role"] == "viewer"
    r = b.patch(f"/api/v1/workspaces/{ws_id}", json={"name": "x"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"


def test_invalid_uuid_is_422(client):
    signup(client, "a@example.com")
    assert client.get("/api/v1/workspaces/not-a-uuid").status_code == 422
