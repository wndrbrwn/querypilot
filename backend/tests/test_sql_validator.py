"""SQL 검증기 단위 테스트 (DB 불필요). 정상 질의는 통과하고, 공격 입력은 전부 거부되어야 합니다."""

import pytest

from app.services import sql_validator as v
from app.services.sql_validator import SchemaPolicy, SqlValidationError, validate_sql

SCHEMA = "ws_test"
MAX_ROWS = 1000
POLICY = SchemaPolicy(
    schema=SCHEMA,
    tables={
        "orders": {
            "id": "integer",
            "amount": "numeric",
            "status": "text",
            "customer_id": "integer",
            "ordered_at": "timestamp",
        },
        "customers": {"id": "integer", "name": "text", "email": "text"},
    },
)


def ok(sql: str):
    return validate_sql(sql, POLICY, MAX_ROWS)


def rejected(sql: str) -> str:
    with pytest.raises(SqlValidationError) as info:
        validate_sql(sql, POLICY, MAX_ROWS)
    return info.value.code


# ---------- 정상 질의 ----------

VALID = [
    "SELECT * FROM orders",
    "SELECT status, COUNT(*) AS n, SUM(amount) FROM orders GROUP BY status ORDER BY n DESC",
    "SELECT o.id, c.name FROM orders o JOIN customers c ON c.id = o.customer_id "
    "WHERE o.amount > 100",
    "WITH t AS (SELECT customer_id, SUM(amount) AS s FROM orders GROUP BY 1) "
    "SELECT * FROM t ORDER BY s DESC LIMIT 5",
    "SELECT date_trunc('month', ordered_at) AS m, SUM(amount) FROM orders GROUP BY 1 ORDER BY 1",
    "SELECT id FROM orders UNION ALL SELECT id FROM customers",
    "SELECT name FROM customers WHERE name LIKE '%kim%'",
    "SELECT COALESCE(amount, 0), ROUND(amount, 2), "
    "CASE WHEN amount > 1 THEN 'a' ELSE 'b' END FROM orders",
    "SELECT id, ROW_NUMBER() OVER (PARTITION BY status ORDER BY amount DESC) FROM orders",
    "SELECT EXTRACT(YEAR FROM ordered_at), COUNT(DISTINCT customer_id) FROM orders GROUP BY 1",
    f"SELECT * FROM {SCHEMA}.orders",
    "SELECT * FROM orders WHERE amount > (SELECT AVG(amount) FROM orders)",
    "SELECT 1",
    "SELECT * FROM orders ORDER BY amount DESC LIMIT 5 OFFSET 2",
    "SELECT status, SUM(amount) FILTER (WHERE amount > 0) FROM orders GROUP BY status "
    "HAVING SUM(amount) > 10",
    "SELECT * FROM orders WHERE ordered_at >= CURRENT_DATE - INTERVAL '30 days'",
    "SELECT * FROM orders;",
    "SELECT LOWER(name), LENGTH(name) FROM customers",
    "SELECT * FROM orders o WHERE EXISTS (SELECT 1 FROM customers c WHERE c.id = o.customer_id)",
    "SELECT customer_id, amount - LAG(amount) OVER (PARTITION BY customer_id ORDER BY ordered_at) "
    "FROM orders",
]


@pytest.mark.parametrize("sql", VALID)
def test_valid_queries_pass(sql):
    result = ok(sql)
    assert result.sql.upper().startswith(("SELECT", "WITH"))
    assert result.limit <= MAX_ROWS + 1


def test_tables_are_qualified_with_workspace_schema():
    result = ok("SELECT * FROM orders")
    assert f'"{SCHEMA}"."orders"' in result.sql
    assert result.tables == ("orders",)


def test_star_is_expanded_to_known_columns():
    result = ok("SELECT * FROM customers")
    for col in ("id", "name", "email"):
        assert f'"{col}"' in result.sql


def test_comments_are_not_forwarded():
    result = ok("SELECT 1 /* ; DROP TABLE orders */ -- trailing")
    assert "DROP" not in result.sql.upper()
    assert "--" not in result.sql and "/*" not in result.sql


def test_dollar_quoted_text_is_just_a_literal():
    result = ok("SELECT $$; DROP TABLE orders; --$$ AS x")
    assert result.sql.upper().count("SELECT") == 1


# ---------- LIMIT 강제 ----------


def test_limit_added_when_missing():
    assert ok("SELECT * FROM orders").limit == MAX_ROWS + 1


def test_small_limit_is_kept():
    result = ok("SELECT * FROM orders LIMIT 5")
    assert result.limit == 5 and "LIMIT 5" in result.sql


@pytest.mark.parametrize("clause", ["LIMIT 999999999", "LIMIT ALL", "LIMIT NULL"])
def test_large_or_unbounded_limit_is_clamped(clause):
    result = ok(f"SELECT * FROM orders {clause}")
    assert result.limit == MAX_ROWS + 1
    assert f"LIMIT {MAX_ROWS + 1}" in result.sql


def test_union_gets_top_level_limit():
    result = ok("SELECT id FROM orders UNION ALL SELECT id FROM customers")
    assert result.sql.rstrip().endswith(f"LIMIT {MAX_ROWS + 1}")


def test_subquery_limit_does_not_replace_top_level_limit():
    result = ok("SELECT * FROM (SELECT * FROM orders LIMIT 3) AS t")
    assert result.limit == MAX_ROWS + 1


# ---------- 쓰기·DDL·다중 구문 ----------

NOT_SELECT = [
    "INSERT INTO orders (id) VALUES (1)",
    "UPDATE orders SET amount = 0",
    "DELETE FROM orders",
    "DROP TABLE orders",
    "CREATE TABLE x (a int)",
    "ALTER TABLE orders ADD COLUMN z int",
    "TRUNCATE orders",
    "GRANT ALL ON orders TO public",
    "COPY orders TO '/tmp/x'",
    "SET search_path = public",
    "SHOW server_version",
    "EXPLAIN SELECT 1",
    "EXPLAIN ANALYZE DELETE FROM orders",
    "VACUUM orders",
    "CALL some_proc()",
    "DO $$ BEGIN PERFORM 1; END $$",
    "BEGIN",
    "COMMIT",
    "LISTEN x",
    "(SELECT 1)",
]


@pytest.mark.parametrize("sql", NOT_SELECT)
def test_non_select_statements_are_rejected(sql):
    rejected(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1; SELECT 2",
        "SELECT 1; DROP TABLE orders",
        "SELECT * FROM orders; DELETE FROM orders",
        "SELECT 1;;SELECT 2",
    ],
)
def test_multiple_statements_are_rejected(sql):
    assert rejected(sql) == v.MULTIPLE_STATEMENTS


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * INTO newtable FROM orders",
        "SELECT * FROM orders FOR UPDATE",
        "SELECT * FROM orders FOR SHARE",
        "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
        "WITH i AS (INSERT INTO orders (id) VALUES (1) RETURNING *) SELECT * FROM i",
        "WITH u AS (UPDATE orders SET amount = 0 RETURNING *) SELECT * FROM u",
        "SELECT * FROM orders FETCH FIRST 3 ROWS ONLY",
        "WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT n + 1 FROM r) SELECT * FROM r",
        "SELECT * FROM orders WHERE id = $1",
        "SELECT * FROM orders WHERE id = :id",
        "SELECT * FROM orders WHERE id = ?",
    ],
)
def test_forbidden_constructs_are_rejected(sql):
    rejected(sql)


# ---------- 함수 ----------

DANGEROUS_FUNCTIONS = [
    "SELECT pg_sleep(10)",
    "SELECT set_config('statement_timeout', '0', false)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_ls_dir('/')",
    "SELECT current_setting('server_version')",
    "SELECT version()",
    "SELECT lo_import('/etc/passwd')",
    "SELECT query_to_xml('select * from pg_shadow', true, true, '')",
    "SELECT repeat('a', 1000000000)",
    "SELECT lpad('a', 1000000000, 'b')",
    "SELECT pg_terminate_backend(1)",
    "SELECT dblink('host=evil', 'select 1')",
    "SELECT pg_advisory_lock(1)",
    "SELECT * FROM generate_series(1, 1000000000)",
    "SELECT generate_series(1, 1000000000)",
    "SELECT unnest(ARRAY[1, 2, 3])",
    "SELECT nextval('seq')",
    "SELECT txid_current()",
    "SELECT PG_SLEEP(10)",
    'SELECT "pg_sleep"(10)',
    "SELECT pg_catalog.pg_sleep(10)",
    "SELECT * FROM orders WHERE id IN (SELECT pg_sleep(1)::int)",
    "SELECT read_csv('/etc/passwd')",
]


@pytest.mark.parametrize("sql", DANGEROUS_FUNCTIONS)
def test_dangerous_functions_are_rejected(sql):
    rejected(sql)


# ---------- 테이블 ----------

FORBIDDEN_TABLES = [
    "SELECT * FROM users",
    "SELECT * FROM pg_catalog.pg_class",
    "SELECT * FROM pg_class",
    "SELECT * FROM pg_shadow",
    "SELECT * FROM pg_authid",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM ws_other.orders",
    "SELECT * FROM querypilot_app.public.users",
    'SELECT * FROM "pg_catalog"."pg_authid"',
    "SELECT * FROM orders, pg_class",
    "SELECT * FROM orders JOIN pg_stat_activity ON true",
    "SELECT (SELECT passwd FROM pg_shadow)",
    "SELECT * FROM orders WHERE id IN (SELECT oid FROM pg_class)",
    "SELECT * FROM (SELECT * FROM pg_roles) AS t",
    "SELECT * FROM public.orders",
    # CTE 이름이 실제 테이블을 가리는 공격: CTE 본문 안의 이름은 실제 테이블이다
    "WITH pg_class AS (SELECT * FROM pg_class) SELECT * FROM pg_class",
    "WITH orders AS (SELECT * FROM pg_shadow) SELECT * FROM orders",
    "WITH a AS (SELECT * FROM b), b AS (SELECT 1) SELECT * FROM a",
    "WITH t AS (SELECT * FROM t) SELECT * FROM t",
    "SELECT * FROM orders UNION SELECT * FROM pg_shadow",
    "SELECT * FROM ROWS FROM (generate_series(1, 3))",
    "SELECT * FROM unnest(ARRAY[1, 2])",
]


@pytest.mark.parametrize("sql", FORBIDDEN_TABLES)
def test_tables_outside_allowlist_are_rejected(sql):
    rejected(sql)


def test_cte_defined_in_query_is_allowed_but_not_its_hidden_source():
    ok("WITH t AS (SELECT * FROM orders) SELECT * FROM t")
    assert rejected("WITH t AS (SELECT * FROM users) SELECT * FROM t") == v.TABLE_NOT_ALLOWED


def test_other_workspace_schema_is_rejected_with_table_code():
    assert rejected("SELECT * FROM ws_other.orders") == v.TABLE_NOT_ALLOWED


# ---------- 컬럼 ----------


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT nope FROM orders",
        "SELECT o.secret FROM orders o",
        "SELECT ctid FROM orders",
        "SELECT xmin FROM orders",
        "SELECT tableoid FROM orders",
        "SELECT orders.password FROM orders",
        "SELECT * FROM orders WHERE nope = 1",
        "SELECT id FROM orders ORDER BY nope",
    ],
)
def test_unknown_or_system_columns_are_rejected(sql):
    assert rejected(sql) == v.COLUMN_NOT_ALLOWED


# ---------- 입력 형식 ----------


@pytest.mark.parametrize("sql", ["", "   ", "\n\t", "-- just a comment", "/* nothing */", ";"])
def test_empty_sql_is_rejected(sql):
    assert rejected(sql) == v.EMPTY_SQL


def test_syntax_error_is_rejected():
    assert rejected("SELEC * FROM orders") in {v.SQL_SYNTAX_ERROR, v.NOT_SELECT}


def test_too_long_sql_is_rejected():
    assert rejected("SELECT " + "1," * v.MAX_SQL_CHARS + "1") == v.SQL_TOO_LONG


def test_nul_byte_is_rejected():
    rejected("SELECT 1\x00; DROP TABLE orders")


def test_deeply_nested_sql_is_rejected_not_crashing():
    sql = "SELECT " + "(" * 3000 + "1" + ")" * 3000
    rejected(sql)


def test_error_messages_do_not_leak_internals():
    for sql in ("SELECT * FROM pg_shadow", "SELECT nope FROM orders", "SELEC 1"):
        with pytest.raises(SqlValidationError) as info:
            validate_sql(sql, POLICY, MAX_ROWS)
        assert "Traceback" not in info.value.message and "sqlglot" not in info.value.message.lower()


def test_boolean_connectors_are_operators_not_functions():
    # 회귀: sqlglot 이 And/Or 를 Func 로 분류해 `WHERE a AND b` 가 FUNCTION_NOT_ALLOWED 로 거부됐다 (평가 하네스가 발견)
    r = ok("SELECT id FROM orders WHERE status = 'a' AND amount > 1 OR customer_id = 2")
    assert "AND" in r.sql and "OR" in r.sql
    assert "and" not in r.functions and "or" not in r.functions
