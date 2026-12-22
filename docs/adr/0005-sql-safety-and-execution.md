# ADR 0005: AI 생성 SQL의 검증과 실행

## 결정
- **원칙:** AI가 만든 SQL은 신뢰하지 않는다. 기본 거부(default-deny)로 알려진 안전한 구성만 통과시키고, 검증기가 뚫려도 DB 권한이 막도록 두 층을 독립적으로 둔다.
- **읽기 전용 롤 `query_reader`** (`app/db/reader_role.py`): 앱 기동 시(lifespan) 멱등으로 생성·갱신하며 실패하면 기동을 중단한다(fail closed).
  - 슈퍼유저/CREATEDB/CREATEROLE/REPLICATION/BYPASSRLS 없음, `default_transaction_read_only=on`, `statement_timeout` 롤 기본값.
  - `PUBLIC` 의 CONNECT 를 회수하고 분석 DB 에만 CONNECT 를 부여 → 앱 DB(users 등)에는 접속 자체가 불가.
  - (ADR 0017 로 변경) Workspace schema 는 직접 읽지 못하고, 실행 시 Workspace 롤로 `SET LOCAL ROLE` 한다.
  - 비밀번호는 `QUERY_READER_PASSWORD`(16자 이상, `change-me*` 거부). 식별자·비밀번호 인용은 `psycopg.sql` 에 맡긴다.
  - 테스트는 `query_reader_test` 롤을 써서 같은 클러스터의 개발 서버 롤과 비밀번호가 충돌하지 않게 한다.
- **엔진 분리:** AI SQL 은 `get_reader_engine()` 으로만 실행한다. 소유자 엔진(`get_analytics_engine`)은 적재·삭제·미리보기용으로만 쓴다. 연결 옵션(읽기 전용, `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout`, `search_path=pg_catalog`)을 롤 설정과 별개로 한 번 더 건다. 풀 크기는 10, 초과 대기는 5초.
- **검증기** (`app/services/sql_validator.py`, SQLGlot, DB 접속 없음):
  1. 파싱 가능·문장 1개·길이 20,000자 이하·NUL 없음.
  2. 최상위는 SELECT 또는 집합 연산. `INSERT/UPDATE/DELETE/DDL/COPY/SET/Command/SELECT INTO/FOR UPDATE/FETCH/파라미터(`$1`, `:x`, `?`)/WITH RECURSIVE` 가 트리 어디에든 있으면 거부(데이터 변경 CTE 포함).
  3. 모든 테이블은 해당 Workspace 허용 목록(`source_tables.physical_name`)에 있어야 한다. 스키마 한정자는 Workspace schema 만 허용하고 모든 테이블에 이를 강제로 붙인다. **CTE 이름이 실제 테이블을 가리는 공격**(`WITH pg_class AS (SELECT * FROM pg_class) ...`)을 막기 위해 이름 비교 대신 SQLGlot scope 로 CTE 참조와 실제 테이블을 구분하고, 분류되지 않은 Table 노드는 거부한다. FROM 의 테이블 함수(`generate_series`, `unnest`)도 거부한다.
  4. **함수는 허용 목록(화이트리스트)** 이다. 타입이 있는 노드는 `sql_name()`, 그 밖은 호출 이름으로 비교한다. `pg_sleep`, `set_config`, `pg_read_file`, `dblink`, `lo_*`, `query_to_xml` 과 메모리 폭탄(`repeat`, `lpad/rpad`), `generate_series`, 배열·JSON 함수는 목록에 없으므로 거부된다. 선택 이유: 차단 목록은 PostgreSQL 에 새로 생기는 위험 함수·확장 함수를 놓칠 수 있고, 화이트리스트는 새 함수가 기본 거부이기 때문이다. 대가는 정상 함수가 거부될 수 있다는 점이며, 오류 메시지에 함수명을 알려 주므로 목록을 의도적으로 확장한다.
  5. 컬럼은 SQLGlot `qualify` 로 허용된 테이블의 컬럼에 해석되어야 한다 (`ctid`, `xmin` 같은 시스템 컬럼과 없는 컬럼 거부). `SELECT *` 는 알려진 컬럼 목록으로 펼쳐진다.
  6. 최상위 LIMIT 을 `행 상한 + 1` 이하로 강제(없거나 `ALL`/`NULL`/큰 값이면 교체). 1행 더 가져와 잘림 여부를 판단한다.
  7. qualify 이후 결과를 같은 규칙으로 한 번 더 검사한다.
- **실행하는 것은 원문이 아니라 AST 에서 다시 생성한 SQL** (주석 제거). 파서 간 해석 차이(원문에서만 의미가 있는 주석·인코딩 트릭)가 DB 까지 가지 않게 하는 완화책이다.
- **실행기** (`app/services/sql_executor.py`): `SET TRANSACTION READ ONLY` → `SET LOCAL statement_timeout` → 실행 → `fetchmany(상한+1)` → 항상 롤백(커밋하지 않음). SQLAlchemy `exec_driver_sql` 은 빈 파라미터를 넘겨 psycopg 가 `LIKE '%a%'` 의 `%` 를 플레이스홀더로 해석하므로, 파라미터 없이 드라이버 커서로 직접 실행한다(재현 후 수정). DB 오류 문구는 사용자 응답에 싣지 않고 `query_runs` 에만 남긴다.
- **실행 기록 `query_runs`** (앱 DB, 마이그레이션 0004): 질문, 제출 원문, 실제 실행 SQL, 상태(`success/rejected/error/timeout`), 오류 코드, 행 수, 잘림 여부, 소요 시간. **거부된 시도도 기록**한다. 설계 문서의 `query_executions` + `audit_logs` 를 하나로 합친 형태다.
- **서비스** (`query_service.run_sql`): 멤버십 확인(비멤버 404, viewer 도 조회 가능) → 허용 목록 생성 → 검증(422) → 실행(오류 400 / 타임아웃 504) → 기록. HTTP API 는 아직 없으며 배치 G 에서 붙인다.
- 기본값: 행 1,000, 실행 10초(`QUERY_MAX_ROWS`, `QUERY_TIMEOUT_MS`).
- **의존성:** `sqlglot>=30.40,<31` 추가(프로젝트 지침 3장 기술 스택에 명시됨).

## 검증한 것
- 검증기 단위 테스트 132개: 정상 질의 통과, 쓰기/DDL/다중 문장/INTO/FOR UPDATE/데이터 변경 CTE/파라미터/재귀, 위험 함수 23종, 시스템 카탈로그·타 schema·CTE 가림 공격, 없는 컬럼·시스템 컬럼, LIMIT 재작성, 주석·달러 인용·NUL·초과 길이·깊은 중첩.
- DB 레벨 테스트: 검증기를 거치지 않은 INSERT/UPDATE/DELETE/TRUNCATE/DROP/ALTER/CREATE/GRANT/COPY PROGRAM/롤 변경/`pg_read_file`/`pg_shadow` 가 읽기 전용 롤에서 전부 실패하고 데이터가 그대로임, 앱 DB 접속 불가, 롤 속성 최소, 기동 코드 멱등, 타임아웃, 오류 후 풀 복구.
- 서비스 테스트: 기록(성공·거부·오류·타임아웃·잘림), 비멤버 404, viewer 허용, 다른 Workspace schema 거부.

## 한계
- ~~Workspace 간 격리는 검증기에 의존한다~~ → ADR 0017 에서 Workspace 별 롤(`SET LOCAL ROLE`)로 DB 레벨 격리를 추가했다.
- `query_reader` 는 PUBLIC 기본 권한으로 `pg_catalog`/`information_schema` 를 읽을 수 있다. 검증기가 막고 있을 뿐이다.
- **민감 컬럼(`is_sensitive`)은 SQL 에서 막지 않는다.** 질문 결과에 이메일 등이 나올 수 있다. 마스킹/차단 정책은 이 ADR 범위 밖이다(LLM 으로 보내는 값은 ADR 0013).
- 클라이언트 측 커서라 결과 전체가 서버 메모리에 올라온다. 행 수는 LIMIT 으로, 응답 크기는 `QUERY_MAX_RESULT_BYTES`(기본 5MB, 근사치, 2026-12-18 추가)로 묶지만 DB→앱 전송 자체는 막지 못한다(타임아웃이 상한).
- 함수 화이트리스트와 `WITH RECURSIVE`/`FETCH`/`generate_series` 거부 때문에 정상적인 질의가 거부될 수 있다. 자동 수정(Phase 4)과 평가 데이터셋(Phase 6)에서 실제 거부율을 보고 조정한다.
- 비정상 쿼리 탐지(반복 차단 경고)는 기록까지만 구현했다. 사용자별 질문 횟수 제한(레이트리밋)도 없다(Phase 5~6).
- `query_runs` 에 제출 SQL 원문이 저장되므로 값에 민감 정보가 있을 수 있다. 보관 기간은 `QUERY_RUN_RETENTION_DAYS`(기본 0 = 무기한, 2026-12-18 사용자 결정)로 정하며, 설정하면 기동 시 지난 기록을 삭제한다. 분석 기록(`agent_runs` 의 질문·SQL)은 이 정책 대상이 아니다.
- `ALTER ROLE ... PASSWORD` 문이 서버 설정(`log_statement`)에 따라 PostgreSQL 로그에 남을 수 있다. 개발 설정에서는 꺼져 있다.
- 새 멤버 역할이나 데이터 소스 종류가 늘면 `build_policy` 를 함께 갱신해야 한다.
