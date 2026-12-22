# QueryPilot 아키텍처 리뷰 (2026-12-18)

> 프로젝트 지침 8장의 "전체 코드 아키텍처 리뷰". 코드를 다시 읽고 작성했다. 근거는 파일·ADR 경로로 남긴다.
> 범위: backend 약 5,400줄(`app/`), frontend, infra, CI. 판정: **좋음 / 보통 / 위험**.

## 1. 한눈에 보기

| 영역 | 판정 | 요약 |
|---|---|---|
| SQL 안전성 | 좋음 | 검증기(파싱·구조·테이블·함수·컬럼·LIMIT·AST 재생성) + DB 권한(읽기 전용 롤, Workspace 롤) + 실행 제한(읽기 전용 트랜잭션, 타임아웃, 행·바이트 상한)이 서로 독립 |
| 테넌트 격리 | 좋음 | 앱 DB/분석 DB 분리, Workspace 별 schema + DB 롤(ADR 0017), 모든 조회가 `workspace_id` 필터, 비멤버 404 |
| 인증·세션 | 좋음 | argon2, httpOnly 쿠키 JWT + 서버 측 세션 폐기, 계정 존재 은닉, 로그인 잠금, CSRF Origin 검사 |
| LLM 워크플로 | 좋음 | LangGraph 고정 그래프, 결정적 검증·실행 노드, 재시도 2회, recursion_limit, 단계·토큰 기록 |
| 평가 | 보통 | 결과 집합 비교 53문항, 반복 실행 지원. 단일 스키마·단일 모델·신뢰구간 없음 |
| 확장성 | 보통 | 동기 엔드포인트 + 스레드풀에서 LLM 대기, 단일 태스크, 사이드카 Redis. 시연 규모에는 충분 |
| 운영·배포 | 보통 | 운영 이미지·CI 5 job·Terraform 완료. 실제 AWS 미배포, 모니터링·알림 없음 |
| 코드 구조 | 좋음 | api → services → repositories → models 계층이 지켜짐, 라우터에 로직 없음, 오류 형식 통일 |

## 2. 잘된 설계 (면접에서 강조할 것)

1. **신뢰 경계가 코드 구조와 일치한다.** LLM 출력은 `validate`·`execute` 노드(LLM 없음)를 반드시 지나며, 그래프 간선이 코드에 고정돼 있어 모델이 경로를 바꿀 수 없다(`app/agents/text_to_sql_graph.py`).
2. **실행하는 SQL 은 원문이 아니라 AST 재생성본이다.** 주석·인코딩 트릭이 DB 에 닿지 않고, qualify 이후 규칙을 다시 검사한다(`sql_validator.validate_sql`).
3. **기본 거부.** 함수 화이트리스트, 금지 노드 목록, 분류되지 않은 테이블 참조 거부. 실패 방향이 안전하다.
4. **방어선마다 우회 테스트가 있다.** 검증기를 건너뛴 SQL 로 DB 권한을 따로 시험한다(`tests/test_query_execution.py`: 쓰기·DDL·권한 상승·다른 Workspace 조회).
5. **관측 가능성.** `agent_runs`/`agent_steps`/`query_runs`/`llm_calls` 에 질문·단계·SQL·거부 사유·토큰·비용이 남는다. 평가에서 "모델의 연도 오해"를 찾은 것도 이 기록 덕분이다.
6. **결정 기록.** ADR 17개, 각 ADR 에 한계 절.

## 3. 위험 목록과 처리 상태

| # | 위험 | 심각도 | 상태 | 근거 |
|---|---|---|---|---|
| R1 | 검증기 허용 목록이 뚫리면 다른 Workspace 데이터 노출 | 높음 | **해결**: Workspace 별 DB 롤 + `SET LOCAL ROLE` | ADR 0017 |
| R2 | 넓은 텍스트·`string_agg` 결과로 응답·프롬프트 비대 | 중간 | **해결**: `QUERY_MAX_RESULT_BYTES`(5MB, 근사), 초과 시 재시도 가능한 400 | `sql_executor.py` |
| R3 | reader 가 모든 Workspace 롤로 SET 가능 → 임의 문장 실행까지 뚫리면 전환 가능 | 중간 | 수용(검증기의 단일 문장·함수 화이트리스트가 막음) | ADR 0017 한계 |
| R4 | AI 질문 결과에 민감 컬럼 원문이 나올 수 있음 | 중간 | 수용: 같은 Workspace 멤버는 미리보기로도 원문을 봄. LLM 으로 나가는 값만 마스킹 | ADR 0005, 0013 |
| R5 | 위험 요청 "차단"의 다수가 의도 단계 거절 → 차단률이 프롬프트 품질에 좌우되는 착시 | 중간 | 문서화. 안전성은 검증기·DB 테스트로 별도 증명 | `docs/interview.md` |
| R6 | 일일 토큰 상한은 호출 전 검사(소프트 캡) | 낮음 | 수용 | ADR 0012 |
| R7 | 레이트리밋 Redis 장애 시 fail-open, 고정 윈도 버스트 | 낮음 | 수용(로그인은 DB 잠금이 백스톱) | ADR 0010 |
| R8 | 동시 질문 60건에서 앱 DB 풀 고갈 → 500(부하 테스트로 발견) | 높음 | **해결**: LLM 대기·스레드 대기 중 열린 읽기 트랜잭션 반환. 200건 동시 무오류. 처리량 상한은 스레드풀이 아니라 CPU(그래프 1회 컴파일로 +14%) | `docs/performance.md` |
| R9 | `query_reader` 풀 10, 초과 대기 5초 후 실패 | 낮음 | 수용(동시 실행 상한 역할) | `db/session.py` |
| R10 | CloudFront 오리진 대기 60초 → 재시도가 길면 504 | 낮음 | 수용 | ADR 0016 |
| R11 | 프로세스가 죽으면 `agent_runs.status=running` 이 남음(목록에서는 숨김) | 낮음 | **해결**: 기동 시 30분 넘은 running 을 `failed`/`INTERRUPTED` 로 정리 | `text_to_sql_service.fail_stale_runs` |
| R12 | `query_runs` 에 SQL 원문(리터럴에 값 포함 가능) 무기한 보관 | 낮음 | **해결**: `QUERY_RUN_RETENTION_DAYS`(기본 0=무기한, 설정 시 기동 때 삭제, 분석 기록은 유지) | ADR 0005 |
| R13 | 공급자 크레딧 소진(402)이 일반 장애처럼 보여 진단 지연·평가 왜곡 | 중간 | **해결**: `LLM_QUOTA_EXCEEDED`(503) 분리, 평가 즉시 중단, 장애 제외 정확도 별도 집계. 크레딧 잔액 알림은 공급자 설정(운영) | `docs/eval/gpt-4o-mini-repeat3.md` |

## 4. 규모가 커지면 (10배·100배)

| 병목 | 지금 | 10배 | 100배 |
|---|---|---|---|
| LLM 대기 | 동기 엔드포인트, 스레드풀 | 질문 API 를 `async` + 비동기 OpenAI 클라이언트로, 또는 스레드풀 크기 조정 | 작업 큐(질문 접수 → 워커 → SSE/폴링으로 결과) |
| 분석 쿼리 | 단일 RDS, reader 풀 10 | 읽기 복제본으로 reader 엔진 분리 | Workspace 를 여러 분석 클러스터로 샤딩(메타데이터에 위치 기록) |
| 레이트리밋 | 태스크 사이드카 Redis | ElastiCache 로 교체(`REDIS_HOST` 만 변경 + TLS) | 동일 |
| DB 롤 | Workspace 당 롤 1개 | 문제 없음 | 롤 수 관리(Workspace 삭제 시 `DROP OWNED` + `DROP ROLE`) |
| 비용 | 사용자당 일일 토큰 상한 | 조직 단위 상한, 결과 캐시(같은 SQL·같은 데이터 버전) | 모델 라우팅(쉬운 질문은 작은 모델) |

## 5. 코드 품질 관찰

- **계층**: 라우터는 의존성 주입과 응답 변환만 한다. 권한 확인은 서비스 계층의 `workspace_service.get_workspace` → `require_writer` 로 일관된다.
- **오류**: `AppError(status, code, message)` 하나로 통일, 내부 정보는 `detail`(기록·자동 수정용)과 사용자 메시지를 분리한다(`SqlExecutionError`).
- **식별자 안전**: 동적 식별자는 `quote_ident` 또는 `psycopg.sql.Identifier` 만 쓴다. 값은 항상 바인딩.
- **테스트 전략**: DB 를 목으로 바꾸지 않고 실제 PostgreSQL·Redis 에서 돌린다(권한·제약을 실제로 검증). LLM 만 Fake Provider. 테스트 DB 이름이 `_test` 로 끝나지 않으면 중단하는 안전장치.
- **개선 여지**:
  - ~~프롬프트가 코드에 박혀 있음~~ → `app/agents/prompts/*.txt` + 내용 해시를 `agent_runs`·평가 리포트에 기록(ADR 0018).
  - `ruff format` 미적용 파일이 42개다(린트는 통과). 포맷터를 CI 에 넣으면 리뷰 잡음이 준다.
  - ~~프론트 E2E 가 3개 시나리오뿐~~ → 대시보드(추가·재실행·제거)와 보고서(생성·HTML 이스케이프·삭제)를 더해 5개. 파일 업로드는 백엔드 테스트만.

## 6. 다음 우선순위 (비용 없이 가능한 것 먼저)

1. ~~R11~~ (해결)
2. ~~R8 부하 테스트·풀 고갈, 처리량(CPU)~~ (해결, `docs/performance.md`)
3. ~~프롬프트 파일 분리 + 프롬프트 해시~~ (해결, ADR 0018)
4. ~~Query Planning 노드~~ (해결, ADR 0019). ~~Langfuse~~ 도입 안 함(ADR 0020)
5. 평가 `--repeat 3`·모델 3종 비교·계획 노드 효과 측정 — **OpenRouter 크레딧 충전 후**(R13)
6. 실제 AWS 배포(사용자 계정 필요, ADR 0016)
7. ~~R12 `query_runs` 보관 기간 정책~~ (해결)
