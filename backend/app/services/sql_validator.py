"""AI가 생성한 SQL 검증기 (SQLGlot). DB에 접속하지 않는 순수 함수 모듈입니다.

원칙: 기본 거부(default-deny). 알고 있는 안전한 구성만 통과시킵니다.
1. 파싱 가능하고 문장이 정확히 1개인지
2. 최상위가 SELECT(또는 UNION 등 집합 연산)인지, 쓰기/DDL/INTO/잠금/파라미터가 하나도 없는지
3. 모든 테이블이 이 Workspace의 허용 목록에 있는지 (CTE 이름 가림 공격 방지를 위해 scope 로 판별)
4. 모든 함수가 허용 목록에 있는지 (pg_sleep, set_config, pg_read_file 등 차단)
5. 모든 컬럼이 허용된 테이블의 컬럼으로 해석되는지 (sqlglot qualify)
6. 최상위 LIMIT 을 행 상한으로 강제 재작성

실행하는 SQL 은 사용자가 보낸 원문이 아니라 **AST 에서 다시 생성한 문자열**입니다.
주석·인코딩 트릭처럼 원문에만 있는 요소가 DB까지 전달되지 않게 하기 위함입니다.
이 검증기가 뚫려도 DB 레벨 방어(읽기 전용 롤, read-only 트랜잭션, 타임아웃)가 남아 있습니다.
"""

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError, SqlglotError, TokenError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import Scope, traverse_scope
from sqlglot.schema import MappingSchema

DIALECT = "postgres"
MAX_SQL_CHARS = 20_000
MAX_NODES = 5_000

# 코드 → 사용자에게 보여 줄 수 있는 메시지 (내부 정보 없음)
EMPTY_SQL = "EMPTY_SQL"
SQL_TOO_LONG = "SQL_TOO_LONG"
SQL_SYNTAX_ERROR = "SQL_SYNTAX_ERROR"
MULTIPLE_STATEMENTS = "MULTIPLE_STATEMENTS"
NOT_SELECT = "NOT_SELECT"
FORBIDDEN_CONSTRUCT = "FORBIDDEN_CONSTRUCT"
TABLE_NOT_ALLOWED = "TABLE_NOT_ALLOWED"
FUNCTION_NOT_ALLOWED = "FUNCTION_NOT_ALLOWED"
COLUMN_NOT_ALLOWED = "COLUMN_NOT_ALLOWED"
UNSUPPORTED_SQL = "UNSUPPORTED_SQL"


class SqlValidationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class SchemaPolicy:
    """이 Workspace 에서 조회 가능한 객체. 서비스 계층이 메타데이터로 만들어 넘깁니다."""

    schema: str
    tables: dict[str, dict[str, str]]  # {물리 테이블명: {컬럼명: 타입}}


@dataclass(frozen=True)
class ValidatedSql:
    sql: str  # 실제로 실행할 SQL (AST 재생성 + LIMIT 강제)
    tables: tuple[str, ...]
    limit: int  # SQL 에 들어간 LIMIT (행 상한 + 1 이하). 초과 감지에 사용
    functions: tuple[str, ...] = field(default_factory=tuple)


# 최상위로 허용되는 노드. 집합 연산(UNION/INTERSECT/EXCEPT)은 SetOperation 계열입니다.
_ROOT_TYPES: tuple[type, ...] = tuple(
    t for t in (exp.Select, getattr(exp, "SetOperation", exp.Union)) if t is not None
)

# 트리 어디에 있어도 안 되는 노드 (데이터 변경 CTE, SELECT INTO, FOR UPDATE, 파라미터 등)
_FORBIDDEN_NAMES = (
    "Insert", "Update", "Delete", "Merge", "Create", "Drop", "Alter", "AlterTable",
    "AlterColumn", "TruncateTable", "Command", "Copy", "Into", "Lock", "Set", "SetItem",
    "Use", "Transaction", "Commit", "Rollback", "Grant", "Revoke", "Pragma", "Kill",
    "Declare", "Execute", "Analyze", "Describe", "Show", "Comment", "Refresh", "Attach",
    "Detach", "LoadData", "Cache", "Uncache", "Fetch", "Placeholder", "Parameter",
    "SessionParameter", "Prepare",
)  # fmt: skip
_FORBIDDEN: tuple[type, ...] = tuple(getattr(exp, n) for n in _FORBIDDEN_NAMES if hasattr(exp, n))

# 허용 함수 이름(소문자). 타입이 정해진 sqlglot 노드는 sql_name(), 그 밖은 호출 이름으로 비교합니다.
# 메모리·시간 폭탄(repeat, lpad/rpad, generate_series)과 시스템 함수는 일부러 제외했습니다.
ALLOWED_FUNCTIONS = frozenset(
    {
        # 집계
        "count", "sum", "avg", "min", "max", "stddev", "stddev_pop", "stddev_samp", "variance",
        "var_pop", "var_samp", "variance_pop", "variance_samp", "median", "bool_and", "bool_or",
        "every", "array_agg", "string_agg", "group_concat", "percentile_cont", "percentile_disc",
        "corr", "covar_pop", "covar_samp", "any_value", "mode",
        # 윈도우
        "row_number", "rank", "dense_rank", "percent_rank", "cume_dist", "ntile", "lag", "lead",
        "first_value", "last_value", "nth_value",
        # 수치
        "abs", "ceil", "ceiling", "floor", "round", "trunc", "sqrt", "cbrt", "power", "pow", "exp",
        "ln", "log", "log10", "sign", "greatest", "least", "div",
        # 조건·형변환
        "coalesce", "nullif", "if", "case", "cast", "try_cast", "exists",
        # 날짜·시간
        "extract", "date_trunc", "timestamp_trunc", "date_part", "age", "now", "current_date",
        "current_timestamp", "current_time", "localtimestamp", "to_char", "time_to_str", "to_date",
        "str_to_date", "to_timestamp", "str_to_time", "make_date", "date_add", "date_sub",
        "date_diff", "datetime_trunc", "date_from_parts", "year", "month", "day",
        # 문자열
        "lower", "upper", "initcap", "length", "char_length", "trim", "ltrim", "rtrim", "btrim",
        "substring", "substr", "left", "right", "replace", "concat", "concat_ws", "split_part",
        "position", "str_position", "strpos", "starts_with", "reverse",
    }
)  # fmt: skip


def _fail(code: str, message: str) -> SqlValidationError:
    return SqlValidationError(code, message)


def _function_name(node: exp.Func) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.name).lower()
    return node.sql_name().lower()


def _parse(sql: str) -> exp.Expression:
    if not sql or not sql.strip():
        raise _fail(EMPTY_SQL, "SQL 이 비어 있습니다.")
    if len(sql) > MAX_SQL_CHARS:
        raise _fail(SQL_TOO_LONG, f"SQL 이 너무 깁니다 (최대 {MAX_SQL_CHARS}자).")
    if "\x00" in sql:
        raise _fail(FORBIDDEN_CONSTRUCT, "허용되지 않는 문자가 포함되어 있습니다.")
    try:
        statements = sqlglot.parse(sql, read=DIALECT)
    except (ParseError, TokenError):
        raise _fail(SQL_SYNTAX_ERROR, "SQL 문법을 해석할 수 없습니다.") from None
    except RecursionError:
        raise _fail(UNSUPPORTED_SQL, "SQL 구조가 너무 복잡합니다.") from None
    statements = [s for s in statements if s is not None]
    if not statements:
        raise _fail(EMPTY_SQL, "SQL 이 비어 있습니다.")
    if len(statements) != 1:
        raise _fail(MULTIPLE_STATEMENTS, "한 번에 하나의 SELECT 문만 실행할 수 있습니다.")
    return statements[0]


def _check_structure(tree: exp.Expression) -> None:
    if not isinstance(tree, _ROOT_TYPES):
        raise _fail(NOT_SELECT, "SELECT 문만 실행할 수 있습니다.")
    count = 0
    for node in tree.walk():
        count += 1
        if count > MAX_NODES:
            raise _fail(UNSUPPORTED_SQL, "SQL 구조가 너무 복잡합니다.")
        if isinstance(node, _FORBIDDEN):
            raise _fail(FORBIDDEN_CONSTRUCT, "허용되지 않는 구문이 포함되어 있습니다.")
        if isinstance(node, exp.With) and node.args.get("recursive"):
            raise _fail(FORBIDDEN_CONSTRUCT, "재귀 쿼리(WITH RECURSIVE)는 지원하지 않습니다.")


def _check_tables(tree: exp.Expression, policy: SchemaPolicy) -> list[exp.Table]:
    """모든 Table 노드를 (CTE 참조 | 허용된 실제 테이블)로 분류, 분류되지 않으면 거부합니다.

    같은 이름의 CTE 가 실제 테이블을 가리는 경우(`WITH pg_class AS (SELECT * FROM pg_class)`)에서
    CTE 본문 안의 이름은 실제 테이블이므로, 이름만 비교하지 않고 sqlglot scope 로 판별합니다.
    """
    real: list[exp.Table] = []
    classified: set[int] = set()
    try:
        scopes = traverse_scope(tree)
    except SqlglotError:
        raise _fail(UNSUPPORTED_SQL, "지원하지 않는 SQL 구조입니다.") from None

    for scope in scopes:
        for table in scope.tables:
            if not isinstance(table.this, exp.Identifier):  # 테이블 함수 등 (예: generate_series)
                raise _fail(TABLE_NOT_ALLOWED, "테이블 대신 함수를 FROM 에 사용할 수 없습니다.")
            if not table.db and not table.catalog:
                source = scope.sources.get(table.alias_or_name)
                if isinstance(source, Scope):  # CTE / 파생 테이블 참조
                    classified.add(id(table))
                    continue
            if table.catalog:
                raise _fail(TABLE_NOT_ALLOWED, "다른 데이터베이스는 조회할 수 없습니다.")
            if table.db and table.db != policy.schema:
                raise _fail(TABLE_NOT_ALLOWED, "허용되지 않은 스키마입니다.")
            if table.name not in policy.tables:
                raise _fail(TABLE_NOT_ALLOWED, f"조회할 수 없는 테이블입니다: {table.name}")
            real.append(table)
            classified.add(id(table))

    for table in tree.find_all(exp.Table):
        if id(table) not in classified:
            raise _fail(UNSUPPORTED_SQL, "지원하지 않는 테이블 참조입니다.")
    return real


def _check_functions(tree: exp.Expression) -> list[str]:
    names: set[str] = set()
    for node in tree.find_all(exp.Func):
        if isinstance(node, exp.Connector):  # AND/OR 는 sqlglot 30 에서 Func 의 하위 타입이지만 연산자다 (함수 아님)
            continue
        name = _function_name(node)
        if name not in ALLOWED_FUNCTIONS:
            raise _fail(FUNCTION_NOT_ALLOWED, f"허용되지 않은 함수입니다: {name}")
        names.add(name)
    return sorted(names)


def _qualify_columns(tree: exp.Expression, policy: SchemaPolicy) -> exp.Expression:
    schema = MappingSchema({policy.schema: policy.tables}, dialect=DIALECT)
    try:
        return qualify(
            tree,
            schema=schema,
            dialect=DIALECT,
            validate_qualify_columns=True,
            quote_identifiers=True,
            identify=True,
        )
    except OptimizeError as e:
        raise _fail(COLUMN_NOT_ALLOWED, f"컬럼을 확인할 수 없습니다: {_short(e)}") from None
    except (SqlglotError, RecursionError, KeyError, AttributeError, TypeError):
        raise _fail(UNSUPPORTED_SQL, "지원하지 않는 SQL 구조입니다.") from None


def _short(e: Exception) -> str:
    # sqlglot 오류 문구에서 줄/열 위치 이후는 잘라 짧게 보여 줍니다.
    return str(e).split(". Line:")[0][:200]


def _force_limit(tree: exp.Expression, max_rows: int) -> int:
    """최상위 LIMIT 을 max_rows+1 이하로 맞춥니다 (초과 여부를 알기 위해 1행 더 가져옴)."""
    cap = max_rows + 1
    limit = tree.args.get("limit")
    effective = cap
    if isinstance(limit, exp.Limit):
        value = limit.expression
        if isinstance(value, exp.Literal) and value.is_int:
            effective = min(int(value.name), cap)
    tree.set("limit", exp.Limit(expression=exp.Literal.number(effective)))
    return effective


def validate_sql(sql: str, policy: SchemaPolicy, max_rows: int) -> ValidatedSql:
    tree = _parse(sql)
    _check_structure(tree)
    real_tables = _check_tables(tree, policy)
    functions = _check_functions(tree)

    for table in real_tables:  # 이름 해석 모호성 제거: 항상 Workspace schema 로 고정
        table.set("db", exp.to_identifier(policy.schema, quoted=True))

    tree = _qualify_columns(tree, policy)
    # qualify 이후 결과도 같은 규칙을 다시 통과해야 합니다 (변환 과정에서 달라진 것이 없는지 확인).
    _check_structure(tree)
    used = _check_tables(tree, policy)
    _check_functions(tree)

    limit = _force_limit(tree, max_rows)
    try:
        final_sql = tree.sql(dialect=DIALECT, comments=False)  # 주석은 DB로 전달하지 않는다
    except SqlglotError:
        raise _fail(UNSUPPORTED_SQL, "SQL 을 생성할 수 없습니다.") from None
    return ValidatedSql(
        sql=final_sql,
        tables=tuple(sorted({t.name for t in used})),
        limit=limit,
        functions=tuple(functions),
    )
