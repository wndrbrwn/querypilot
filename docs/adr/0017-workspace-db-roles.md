# ADR 0017: Workspace 별 DB 롤로 격리 (검증기 의존 제거)

## 배경
ADR 0005 의 가장 큰 한계: `query_reader` 가 모든 `ws_*` schema 를 SELECT 할 수 있어, Workspace 간 격리가 SQL 검증기의 테이블 허용 목록 하나에 의존했다. 검증기 버그(인용 규칙 차이, CTE 이름 혼동 등) 하나로 다른 Workspace 데이터가 보일 수 있었다.

## 결정
- Workspace 마다 롤 `qp_ws_<hex>`(NOLOGIN, NOINHERIT)를 만든다. 권한은 **자기 schema 의 USAGE + 테이블 SELECT** 뿐이다(`ALTER DEFAULT PRIVILEGES ... IN SCHEMA` 로 나중에 업로드되는 테이블도 포함).
- `query_reader` 는 각 Workspace 롤의 멤버지만 `WITH INHERIT FALSE, SET TRUE`(PostgreSQL 16+) → **SET ROLE 없이는 어떤 Workspace schema 도 읽지 못한다.** 예전 구조의 전역 기본 권한·직접 권한은 기동 시 회수한다(멱등 마이그레이션).
- 실행기(`sql_executor.execute`)는 `schema` 인자가 필수이고, 읽기 전용 트랜잭션 안에서 `SET LOCAL ROLE qp_<schema>` 후 SQL 을 실행한다. `LOCAL` 이라 롤백과 함께 원래 롤로 돌아가 풀 연결이 오염되지 않는다. 프롬프트용 값 샘플 조회(ADR 0013)도 같은 방식.
- schema·롤 생성은 `app/db/workspace_roles.ensure_workspace_schema` 한 곳에서 한다(샘플 적재·업로드 공통). 동시 요청의 `CREATE ROLE` 경합은 `duplicate_object`/`unique_violation` 을 무시해 처리.
- 대안 비교: Row-Level Security 는 테이블마다 workspace_id 컬럼이 있어야 해 업로드 테이블 구조와 맞지 않는다. Workspace 마다 로그인 롤 + 연결 풀은 풀 수가 Workspace 수만큼 늘어난다. `SET LOCAL ROLE` 은 풀 하나로 DB 레벨 격리를 얻는다.

## 결과
- 검증기를 우회해 다른 Workspace 테이블을 직접 지목한 SQL 이 `permission denied` 로 실패함을 테스트로 증명(`test_workspace_role_cannot_read_other_workspace`). reader 단독 접근 실패, 예전 권한 회수도 테스트.
- pytest 421 통과, 평가 오라클 53/53(실행 경로 전체 회귀 없음).

## 한계
- `query_reader` 는 모든 Workspace 롤로 **전환할 수 있다**(SET 옵션). 검증기의 단일 문장·함수 화이트리스트(`set_config` 거부)까지 동시에 뚫려 임의 문장을 실행할 수 있다면 롤을 바꿀 수 있다. 즉 "테이블 허용 목록 실패"는 DB 가 막고, "임의 문장 실행"은 여전히 검증기 + 읽기 전용 롤이 막는다. 완전 분리는 Workspace 별 로그인 롤(풀 분리)이 필요하다.
- 롤은 클러스터 전역 객체라 Workspace 수만큼 늘어난다. Workspace 삭제 기능이 생기면 `DROP OWNED BY` + `DROP ROLE` 정리가 필요하다. 테스트 실행도 같은 클러스터에 롤을 남긴다(권한이 없는 NOLOGIN 롤, schema 는 테스트마다 삭제).
- 미리보기·적재는 여전히 소유자 엔진(AI SQL 이 아니라 서버 코드가 식별자를 조합)이다.
