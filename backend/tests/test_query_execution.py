"""읽기 전용 롤 · 실행기 · query_runs 기록 테스트 (실제 PostgreSQL).

핵심 증명: 검증기를 일부러 우회한 SQL(쓰기·DDL)을 보내도 DB 레벨에서 실패하고 데이터가 그대로다.
"""

import uuid

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.query_run import QueryRun
from app.models.user import User
from app.models.workspace import ROLE_VIEWER, WorkspaceMember
from app.services import query_service, sql_executor
from app.services.sql_validator import ValidatedSql

PW = "correct-horse-1"


def signup(client, email):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201


def make_ws_with_sample(client) -> uuid.UUID:
    ws_id = client.post("/api/v1/workspaces", json={"name": "WS"}).json()["id"]
    assert client.post(f"/api/v1/workspaces/{ws_id}/data-sources/sample").status_code == 201
    return uuid.UUID(ws_id)


def schema_of(ws_id: uuid.UUID) -> str:
    return f"ws_{ws_id.hex}"


def raw(sql: str) -> ValidatedSql:
    """검증기를 거치지 않은 SQL (롤/트랜잭션 방어선만 시험하기 위함)."""
    return ValidatedSql(sql=sql, tables=(), limit=1001)


@pytest.fixture
def setup(client, db_session):
    signup(client, "a@example.com")
    ws_id = make_ws_with_sample(client)
    user = db_session.scalar(select(User).where(User.email == "a@example.com"))
    return user, ws_id


# ---------- DB 롤 권한 ----------


def test_reader_alone_cannot_read_workspace_tables(setup, reader_engine):
    # query_reader 는 Workspace 롤을 상속하지 않는다(INHERIT FALSE). SET ROLE 없이는 permission denied
    _, ws_id = setup
    with reader_engine.connect() as conn:
        with pytest.raises(ProgrammingError):
            conn.execute(text(f'SELECT count(*) FROM "{schema_of(ws_id)}"."orders"'))


def test_workspace_role_can_select_own_tables(setup, reader_engine):
    _, ws_id = setup
    s = schema_of(ws_id)
    result = sql_executor.execute(reader_engine, raw(f'SELECT count(*) FROM "{s}"."orders"'), 10, 5000, schema=s)
    assert result.rows == [[1500]]


def test_workspace_role_cannot_read_other_workspace(client, setup, reader_engine, analytics_engine):
    # 검증기를 우회해 다른 Workspace 의 테이블을 직접 지목해도 DB 권한이 막는다 (ADR 0017)
    _, ws_a = setup
    client.post("/api/v1/auth/logout")
    signup(client, "b@example.com")
    ws_b = make_ws_with_sample(client)
    sql = f'SELECT count(*) FROM "{schema_of(ws_b)}"."orders"'
    with pytest.raises(sql_executor.SqlExecutionError) as info:
        sql_executor.execute(reader_engine, raw(sql), 10, 5000, schema=schema_of(ws_a))
    assert info.value.code == "QUERY_FAILED" and "permission denied" in info.value.detail


def test_executor_rejects_malformed_schema(reader_engine):
    with pytest.raises(ValueError):
        sql_executor.execute(reader_engine, raw("SELECT 1"), 10, 1000, schema="public; DROP")


def test_ensure_query_reader_migrates_old_grants(setup, analytics_engine, engine):
    # 예전 구조(reader 가 schema 를 직접 읽음)에서 기동하면 직접 권한이 회수되고 Workspace 롤이 생긴다
    from app.db.reader_role import ensure_query_reader

    _, ws_id = setup
    s = schema_of(ws_id)
    reader = get_settings().query_reader_user
    with analytics_engine.begin() as conn:
        conn.execute(text(f'GRANT USAGE ON SCHEMA "{s}" TO {reader}'))
        conn.execute(text(f'GRANT SELECT ON ALL TABLES IN SCHEMA "{s}" TO {reader}'))
    ensure_query_reader(analytics_engine, get_settings())
    with analytics_engine.connect() as conn:
        assert not conn.scalar(text(f"SELECT has_schema_privilege('{reader}', '{s}', 'USAGE')"))
        assert conn.scalar(text(f"SELECT has_schema_privilege('qp_{s}', '{s}', 'USAGE')"))


def test_reader_sees_tables_created_after_role(setup, analytics_engine, reader_engine):
    # 업로드처럼 나중에 만들어지는 테이블도 기본 권한으로 SELECT 가 가능해야 한다
    _, ws_id = setup
    s = schema_of(ws_id)
    with analytics_engine.begin() as conn:
        conn.execute(text(f'CREATE TABLE "{s}"."late" (a integer)'))
        conn.execute(text(f'INSERT INTO "{s}"."late" VALUES (1)'))
    assert sql_executor.execute(reader_engine, raw(f'SELECT a FROM "{s}"."late"'), 10, 5000, schema=s).rows == [[1]]


@pytest.mark.parametrize(
    "template",
    [
        'INSERT INTO "{s}"."orders" (id, customer_id, order_date, status) VALUES (999999, 1, now(), \'x\')',
        'UPDATE "{s}"."orders" SET status = \'hacked\'',
        'DELETE FROM "{s}"."orders"',
        'TRUNCATE "{s}"."orders"',
        'DROP TABLE "{s}"."orders"',
        'ALTER TABLE "{s}"."orders" ADD COLUMN z integer',
        'CREATE TABLE "{s}"."evil" (a integer)',
        "CREATE TABLE public.evil (a integer)",
        "CREATE SCHEMA evil",
        'GRANT ALL ON "{s}"."orders" TO PUBLIC',
        "CREATE ROLE evil LOGIN",
        "ALTER ROLE query_reader_test SUPERUSER",
        'COPY "{s}"."orders" TO PROGRAM \'id\'',
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT * FROM pg_shadow",
        "SELECT * FROM pg_authid",
    ],
)
def test_reader_role_cannot_write_or_escalate(setup, reader_engine, analytics_engine, template):
    _, ws_id = setup
    s = schema_of(ws_id)
    with pytest.raises(sql_executor.SqlExecutionError) as info:
        sql_executor.execute(reader_engine, raw(template.format(s=s)), 1000, 5000, schema=s)
    assert info.value.code == "QUERY_FAILED"
    with analytics_engine.connect() as conn:  # 데이터는 그대로
        assert conn.scalar(text(f'SELECT count(*) FROM "{s}"."orders"')) == 1500
        assert conn.scalar(text("SELECT count(*) FROM pg_namespace WHERE nspname = 'evil'")) == 0


def test_reader_role_attributes_are_minimal(engine):
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
                "FROM pg_roles WHERE rolname = :n"
            ),
            {"n": get_settings().query_reader_user},
        ).one()
    assert not any(row)


def test_reader_cannot_connect_to_app_database():
    s = get_settings()
    url = s.reader_database_url.set(database=s.postgres_app_db)
    eng = create_engine(url)
    try:
        with pytest.raises(OperationalError):
            with eng.connect():
                pass
    finally:
        eng.dispose()


def test_ensure_query_reader_is_idempotent(analytics_engine):
    from app.db.reader_role import ensure_query_reader

    ensure_query_reader(analytics_engine, get_settings())
    ensure_query_reader(analytics_engine, get_settings())


# ---------- 실행기 ----------


def test_executor_returns_columns_and_rows(setup, reader_engine):
    _, ws_id = setup
    sql = f'SELECT id, name FROM "{schema_of(ws_id)}"."regions" ORDER BY id LIMIT 3'
    result = sql_executor.execute(reader_engine, raw(sql), 1000, 5000, schema=schema_of(ws_id))
    assert result.columns == ["id", "name"]
    assert len(result.rows) == 3 and not result.truncated


def test_executor_flags_truncation(setup, reader_engine):
    _, ws_id = setup
    sql = f'SELECT id FROM "{schema_of(ws_id)}"."orders" ORDER BY id'
    result = sql_executor.execute(reader_engine, raw(sql), 10, 5000, schema=schema_of(ws_id))
    assert len(result.rows) == 10 and result.truncated


def test_executor_handles_percent_and_colon_in_sql(setup, reader_engine):
    # LIKE '%...%' 와 ':' 가 바인딩 구문으로 오해되면 안 된다
    _, ws_id = setup
    table = f'"{schema_of(ws_id)}"."customers"'
    sql = f"SELECT count(*) FROM {table} WHERE name LIKE '%a%' OR name = 'x:y'"
    result = sql_executor.execute(reader_engine, raw(sql), 1000, 5000, schema=schema_of(ws_id))
    assert result.rows[0][0] >= 0


def test_executor_timeout(setup, reader_engine):
    _, ws_id = setup
    s = schema_of(ws_id)
    sql = f'SELECT count(*) FROM "{s}"."orders" a, "{s}"."orders" b, "{s}"."orders" c'
    with pytest.raises(sql_executor.SqlExecutionError) as info:
        sql_executor.execute(reader_engine, raw(sql), 1000, 200, schema=s)
    assert info.value.code == "QUERY_TIMEOUT" and info.value.timed_out


def test_pool_recovers_after_errors(setup, reader_engine):
    _, ws_id = setup
    for _ in range(reader_engine.pool.size() + 3):
        with pytest.raises(sql_executor.SqlExecutionError):
            sql_executor.execute(reader_engine, raw("SELECT 1/0"), 10, 1000, schema=schema_of(ws_id))
    assert sql_executor.execute(reader_engine, raw("SELECT 1"), 10, 1000, schema=schema_of(ws_id)).rows == [[1]]


# ---------- 서비스 (검증 + 실행 + 기록) ----------


def runs(db_session):
    db_session.expire_all()
    return list(db_session.scalars(select(QueryRun).order_by(QueryRun.created_at)))


def test_run_sql_success_is_recorded(setup, db_session, reader_engine):
    user, ws_id = setup
    out = query_service.run_sql(
        db_session,
        reader_engine,
        user,
        ws_id,
        "SELECT status, COUNT(*) AS n FROM orders GROUP BY status ORDER BY n DESC",
        question="상태별 주문 수",
    )
    assert out.columns == ["status", "n"] and out.rows
    assert sum(r[1] for r in out.rows) == 1500
    [run] = runs(db_session)
    assert run.status == "success" and run.workspace_id == ws_id and run.user_id == user.id
    assert run.question == "상태별 주문 수"
    assert run.row_count == len(out.rows) and run.executed_sql == out.executed_sql
    assert f'"{schema_of(ws_id)}"' in run.executed_sql


def test_run_sql_rejection_is_recorded_and_not_executed(setup, db_session, reader_engine):
    user, ws_id = setup
    with pytest.raises(AppError) as info:
        query_service.run_sql(db_session, reader_engine, user, ws_id, "DELETE FROM orders")
    assert info.value.status_code == 422 and info.value.code == "NOT_SELECT"
    [run] = runs(db_session)
    assert run.status == "rejected" and run.executed_sql is None
    assert run.submitted_sql == "DELETE FROM orders" and run.error_code == "NOT_SELECT"


def test_run_sql_db_error_is_recorded_without_leaking_detail(setup, db_session, reader_engine):
    user, ws_id = setup
    with pytest.raises(AppError) as info:
        query_service.run_sql(db_session, reader_engine, user, ws_id, "SELECT 1/0 AS x")
    assert info.value.status_code == 400 and info.value.code == "QUERY_FAILED"
    assert "division" not in info.value.message.lower()
    [run] = runs(db_session)
    assert run.status == "error" and run.executed_sql


def test_run_sql_timeout(setup, db_session, reader_engine, monkeypatch):
    user, ws_id = setup
    monkeypatch.setattr(get_settings(), "query_timeout_ms", 200)
    with pytest.raises(AppError) as info:
        query_service.run_sql(
            db_session,
            reader_engine,
            user,
            ws_id,
            "SELECT COUNT(*) FROM orders a, orders b, orders c",
        )
    assert info.value.status_code == 504 and info.value.code == "QUERY_TIMEOUT"
    assert runs(db_session)[0].status == "timeout"


def test_run_sql_truncates_to_row_cap(setup, db_session, reader_engine, monkeypatch):
    user, ws_id = setup
    monkeypatch.setattr(get_settings(), "query_max_rows", 7)
    out = query_service.run_sql(db_session, reader_engine, user, ws_id, "SELECT id FROM orders")
    assert len(out.rows) == 7 and out.truncated
    assert runs(db_session)[0].truncated is True


def test_hit_limit_marks_top_n_results(setup, db_session, reader_engine):
    user, ws_id = setup
    top = query_service.run_sql(db_session, reader_engine, user, ws_id, "SELECT name FROM regions LIMIT 3")
    assert top.hit_limit and not top.truncated
    full = query_service.run_sql(db_session, reader_engine, user, ws_id, "SELECT name FROM regions")
    assert not full.hit_limit


def test_non_member_gets_404_and_no_run_recorded(setup, client_factory, db_session, reader_engine):
    _, ws_id = setup
    other = client_factory()
    signup(other, "b@example.com")
    stranger = db_session.scalar(select(User).where(User.email == "b@example.com"))
    with pytest.raises(AppError) as info:
        query_service.run_sql(db_session, reader_engine, stranger, ws_id, "SELECT 1")
    assert info.value.status_code == 404
    assert runs(db_session) == []


def test_viewer_can_run_queries(setup, client_factory, db_session, reader_engine):
    _, ws_id = setup
    other = client_factory()
    signup(other, "v@example.com")
    viewer = db_session.scalar(select(User).where(User.email == "v@example.com"))
    db_session.add(WorkspaceMember(workspace_id=ws_id, user_id=viewer.id, role=ROLE_VIEWER))
    db_session.commit()
    out = query_service.run_sql(db_session, reader_engine, viewer, ws_id, "SELECT COUNT(*) FROM regions")
    assert out.rows[0][0] > 0


def test_cannot_query_another_workspaces_data(setup, client_factory, db_session, reader_engine):
    user_a, ws_a = setup
    client_b = client_factory()
    signup(client_b, "b@example.com")
    ws_b = make_ws_with_sample(client_b)

    # 다른 Workspace schema 를 직접 지정
    with pytest.raises(AppError) as info:
        query_service.run_sql(db_session, reader_engine, user_a, ws_a, f'SELECT * FROM "{schema_of(ws_b)}"."orders"')
    assert info.value.code == "TABLE_NOT_ALLOWED"

    # 앱 DB 테이블 이름도 분석 DB 허용 목록에 없으므로 거부된다
    with pytest.raises(AppError) as info:
        query_service.run_sql(db_session, reader_engine, user_a, ws_a, "SELECT * FROM users")
    assert info.value.code == "TABLE_NOT_ALLOWED"
    assert [r.status for r in runs(db_session)] == ["rejected", "rejected"]


def test_executor_rejects_oversized_result(setup, reader_engine):
    # 행 수는 상한 안이어도 바이트가 크면 거부 (넓은 텍스트·string_agg 대비)
    _, ws_id = setup
    sql = "SELECT repeat('x', 2000) AS big FROM generate_series(1, 10)"
    with pytest.raises(sql_executor.SqlExecutionError) as info:
        sql_executor.execute(reader_engine, raw(sql), 100, 5000, schema=schema_of(ws_id), max_bytes=10_000)
    assert info.value.code == "RESULT_TOO_LARGE"
    ok = sql_executor.execute(reader_engine, raw(sql), 100, 5000, schema=schema_of(ws_id), max_bytes=50_000)
    assert len(ok.rows) == 10
