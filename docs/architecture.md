# QueryPilot Architecture

> 상태: Phase 0 설계 확정본 + 구현 현황(5·6장). 구현하면서 변경이 생기면 `docs/adr/`에 결정 기록을 남기고 이 문서를 갱신한다. 설계 시점과 달라진 점은 각 "구현 현황"과 ADR 이 우선한다.

## 1. 제품 정의

자연어 질문을 받아 DB 스키마를 이해하고, 검증된 SQL을 읽기 전용으로 실행한 뒤, 표/차트/설명으로 돌려주는 AI 데이터 분석 플랫폼.
핵심 가치는 "SQL을 몰라도 분석할 수 있고, 그 결과를 신뢰할 수 있다"이다.

| 층 | 내용 | 우선순위 |
|---|---|---|
| 신뢰 코어 | SQL 안전성 검증, 읽기 전용 실행, 평가 데이터셋 | 최상 |
| 분석 코어 | 스키마 이해, Text-to-SQL, LangGraph 워크플로, 시각화 | 상 |
| 서비스 껍데기 | 인증, Workspace, 기록, 대시보드, 보고서 | 중 |

MVP(Phase 1~4): 로그인 → 샘플/CSV/Excel 데이터 → 자연어 질문 → 검증된 SQL 실행 → 표/차트 + 설명.
MVP 제외: 외부 PostgreSQL 연결, 세분화된 RBAC, 대시보드 공유, 비용 최적화.

## 2. 시스템 구성

```
Frontend (React + TS)
  │  REST (JSON), 진행 상황은 SSE
FastAPI
  api/ → services/ → repositories/
           ├─ agents/ (LangGraph)  └─ tools/ (schema_search, sql_validator, sql_executor, chart_builder)
           └─ llm/ (OpenAI 호환 Provider 어댑터)
  │ app_user (읽기/쓰기)            │ query_reader (읽기 전용)
App DB                            Analytics DB
(사용자, Workspace, 기록)          (샘플 + 업로드 데이터, Workspace별 schema)
```

### 핵심 결정
1. **App DB와 Analytics DB를 분리한다.** AI는 Analytics DB만 조회하며 App DB에는 접근할 수 없다. MVP는 PostgreSQL 인스턴스 하나에 논리 DB 두 개로 시작하고, 롤과 연결 문자열은 처음부터 분리한다.
2. **업로드 데이터는 Workspace별 schema(`ws_<id>`)의 테이블로 적재한다.** 샘플 데이터와 업로드 데이터를 같은 방식(SQL)으로 조회하므로 Text-to-SQL 엔진이 하나로 유지된다.
3. **LLM 호출은 `llm/` 어댑터만 거친다.** 모델명, base_url, API 키는 환경설정으로 교체한다.
4. **Redis는 Phase 5(배치 M)에 레이트리밋 전용으로 도입했다(fail-open). Langfuse는 도입하지 않기로 했다(ADR 0020).** Phase 3부터 자체 `llm_calls` 테이블(토큰·지연·비용)과 `agent_runs/agent_steps` 로 호출·노드를 먼저 기록한다.

### 백엔드 계층 규칙
- `api/`: HTTP 입출력만. 비즈니스 로직 금지
- `services/`: 유스케이스 단위 로직
- `repositories/`: DB 접근만. 모든 조회는 `workspace_id`로 필터링을 강제
- `agents/`, `tools/`: 서비스 계층에서만 호출

## 3. 데이터 모델 (App DB)

| Phase | 테이블 |
|---|---|
| 1 | `users`, `workspaces`, `workspace_members(role: owner/editor/viewer)`, `auth_sessions`(Phase 5, 0009) |
| 2 | `data_sources`, `source_tables`, `source_columns(null_ratio, distinct_count, is_sensitive ...)`, `uploads` |
| 3 | `query_runs`(실행·감사 기록, 구현됨), `conversations`, `queries`, `llm_calls` |
| 4 | `agent_runs`, `agent_steps` (구현됨, 0006) |
| 5 | 분석 기록·즐겨찾기·차트 스펙은 `agent_runs` 확장(0007), `dashboards`, `dashboard_items`, `reports`, `report_items` (0008, 구현됨) |
| 6 | 평가는 DB 테이블 대신 파일로 둔다(`app/eval/dataset.json`, 리포트 JSON/MD). 설계 시점의 `eval_*` 테이블은 만들지 않았다(ADR 0011). 비용 상한은 `llm_calls` 합산(ADR 0012) |

관계: `users ─< workspace_members >─ workspaces ─< data_sources ─< source_tables ─< source_columns`,
`workspaces ─< conversations ─< queries ─< query_executions / llm_calls / agent_runs ─< agent_steps`

## 4. AI Agent Workflow (LangGraph)

> 아래는 Phase 0 설계안이다. **실제 구현된 그래프**는 `intent → generate → validate → execute → visualize → analyze` 6개 노드이며 README 의 다이어그램과 5장 "구현 현황"(ADR 0007)이 정본이다. SSE 진행 스트리밍·Query Planning 노드는 구현하지 않았다.

```
Question → 1.Intent Analysis ──(모호)──► Clarify (사용자에게 질문, 중단/재개)
        → 2.Schema Retrieval → 3.Query Planning
        → 4.SQL Generation → 5.SQL Validation → 6.SQL Execution
             ▲   (검증 위반 / 실행 오류 시 최대 2회 재생성)  │
             └──────────────────────────────────────────────┘
        → 7.Result Analysis → 8.Visualization(ChartSpec 검증) → 9.Final Response
```

- 결정적 노드(Validation, Execution, Schema Retrieval 일부)는 LLM 없이 코드로 동작한다. 안전성 판단을 LLM에 맡기지 않는다.
- SQL 수정은 최대 2회, 전체 단계 수에도 상한을 둔다. 초과하면 실패 사유를 설명하고 종료한다.
- State는 하나의 Pydantic 모델: `question, intent, relevant_schema, plan, sql, validation_result, result_preview, retry_count, chart_spec, token_usage`
- LLM에는 결과 전체가 아니라 요약과 상위 N행만 전달한다.
- 모든 노드의 입출력과 소요 시간은 `agent_steps`에 기록한다.

## 5. 디렉터리 구조

```
querypilot/
├── backend/
│   ├── app/ {api, core, db, models, schemas, repositories, services, llm, agents, tools, eval(Phase 6)} + main.py
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
├── frontend/ {src/{app, components, features, pages, hooks, api, types, styles}, package.json, vite.config.ts}
├── infra/ {docker-compose.yml(개발), docker-compose.e2e.yml, docker-compose.prod.yml, Dockerfile(운영 이미지, ADR 0014)}
├── docs/ {architecture.md, security.md, api.md, adr/}
├── .github/workflows/ci.yml (backend·frontend·e2e·image)
├── .env.example · .gitignore · README.md
```

### 구현 현황: Phase 2 (데이터 관리)
- 샘플 이커머스 데이터(시드 42 고정)와 CSV/XLSX 업로드는 모두 분석 DB의 `ws_<uuid hex>` schema에 적재된다. 메타데이터(`data_sources → source_tables → source_columns`)는 앱 DB에 저장하며, 이것이 Phase 3의 스키마 컨텍스트와 허용 객체 목록의 근거가 된다. (ADR 0003)
- 업로드는 파일 바이트를 요청 본문으로 받아 메모리에서 검증·파싱한 뒤 적재한다. 원본은 저장하지 않는다. (ADR 0004)
- 분석 DB 식별자는 `app/db/identifiers.py`의 `quote_ident`만 통과시키고, 값은 바인딩 파라미터로만 전달한다.
- 검증: pytest 111개, Vitest 13개, 브라우저 수동 시나리오(가입 → Workspace → 샘플 → CSV/XLSX 업로드 → 삭제) 통과 (2026-12-17).

### 구현 현황: Phase 3 배치 F (SQL 안전성·실행 엔진)
- `app/db/reader_role.py`: 앱 기동 시 읽기 전용 롤 `query_reader` 를 멱등 생성(분석 DB 에만 CONNECT). `app/db/workspace_roles.py`: Workspace 별 롤 `qp_ws_<hex>`(자기 schema SELECT 만), 실행기는 `SET LOCAL ROLE` 로 전환(ADR 0017). `get_reader_engine()` 은 AI SQL 전용이며 소유자 엔진과 분리된다.
- `app/services/sql_validator.py`: SQLGlot 기반 검증기(SELECT 만, 테이블·컬럼·함수 허용 목록, LIMIT 강제, AST 재생성). `sql_executor.py`: 읽기 전용 트랜잭션·타임아웃·행 상한. `query_service.run_sql`: 멤버십 → 검증 → 실행 → `query_runs` 기록.
- 앱 DB 에 `query_runs` 추가(마이그레이션 0004). 설계상의 `query_executions`/`audit_logs` 를 하나로 합쳤다. HTTP API 는 배치 G 에서 붙인다. 결정과 한계는 ADR 0005.
- 검증: pytest 281개 통과 (2026-12-17).

## 6. 기술 스택과 도입 시점

| 기술 | 도입 | 선택 이유 |
|---|---|---|
| FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic | Phase 1 | 타입 기반 검증, 자동 OpenAPI, AI 생태계와 직결 |
| PostgreSQL | Phase 1 | 롤/schema/`statement_timeout` 제어가 강력, 앱 DB와 분석 DB를 한 엔진으로 통일 |
| React, TypeScript, Vite, Tailwind, shadcn/ui, React Router, TanStack Query | Phase 1 | 취업 시장 표준, SSR이 필요 없는 대시보드형 앱에 적합 |
| openapi-typescript | Phase 1 | 백엔드 스키마에서 프론트 타입 자동 생성 |
| Pandas, openpyxl | Phase 2 | CSV/Excel 파싱과 타입 추론 |
| SQLGlot, OpenAI SDK(어댑터) | Phase 3 | AST 기반 검증/재작성, OpenAI 호환 API로 공급자 교체 |
| LangGraph | Phase 4 | 노드/분기/재시도 상한이 명시적인 통제 가능한 워크플로 |
| Recharts, Playwright(핵심 2~3개) | Phase 5 | 선언형 차트, 핵심 시나리오 E2E |
| Redis, Langfuse | Phase 5~6 | 레이트리밋/큐, LLM 추적 |
| GitHub Actions, AWS | Phase 7 | CI/CD, ECS Fargate · RDS · S3 검토 |

기술 버전은 Phase 1 시작 시점에 공식 호환성을 확인해 확정하고 잠금 파일에 기록한다.

## 7. 개발 로드맵과 완료 기준

| Phase | 내용 | 기간(주 10~15h) | 완료 기준 |
|---|---|---|---|
| 0 | 설계 | 완료 | 설계 승인, 문서화 |
| 1 | 기본 서비스 | 1.5~2주 | `docker compose up` 전체 실행, 가입/로그인/Workspace, 타입 자동 생성, 기본 테스트 통과 |
| 2 | 데이터 관리 | 2주 | 샘플 로드, CSV/Excel 업로드 적재, 컬럼 프로파일링, 미리보기, 악성 파일 거부 테스트 |
| 3 | Text-to-SQL | 2~3주 | 질문→SQL→검증→실행→표시, 우회 SQL 테스트 100% 차단, 읽기 전용 롤 쓰기 실패 확인 |
| 4 | AI Agent | 2~3주 | 전체 워크플로, 모호 질문 되묻기, SQL 자동 수정(최대 2회), 노드별 기록 |
| 5 | 대시보드/분석 | 2~3주 | 차트 추천(스키마 검증), 인사이트, 기록/즐겨찾기, 내보내기, 보고서, E2E 2~3개 |
| 6 | 평가/고도화 | 2주 | 평가 케이스 50개 이상, 모델 2종 이상 비교, Langfuse, 보안 테스트 |
| 7 | 배포/포트폴리오 | 2주 | CI 통과, AWS 배포, README/다이어그램, 시연 영상, 면접 대비 문서 |

샘플 데이터는 이커머스형(주문, 주문상세, 상품, 고객, 지역)으로 한다.

### 구현 현황: Phase 3 후반 ~ Phase 6 (배치 G~O)
- **LLM 계층(G)**: `app/llm/` — `LLMProvider.complete_json()` 한 메서드. OpenAI 호환 어댑터와 Fake/Routed Fake(테스트용). 모델·base_url·키·단가는 환경변수. 모든 호출은 `llm_calls`(토큰·지연·비용·프롬프트 SHA-256, 원문은 저장 안 함)에 기록. 스키마 컨텍스트는 메타데이터에서만 만들고 샘플 값을 프롬프트에 넣지 않는다. (ADR 0006)
- **워크플로(I)**: LangGraph `intent → generate → validate → execute → visualize → analyze`. validate·execute 는 LLM 없는 결정적 노드로 ADR 0005 경로를 그대로 호출한다. 검증·실행 오류 시 최대 2회 재생성, 전체 `recursion_limit=20`. 설계 문서의 Schema Retrieval·Query Planning 은 별도 노드로 두지 않고 스키마 컨텍스트 + 생성 노드에 합쳤다(스키마가 작아 검색이 불필요, 복합 분해는 미구현). (ADR 0007)
- **분석 기록·내보내기·차트(K)**: 분석 = `agent_runs` 확장, 결과 재실행(저장은 SQL, 값이 아님), CSV/XLSX 내보내기, 규칙 기반 차트 추천(ChartSpec 스키마 검증 후 Recharts). (ADR 0008)
- **대시보드·보고서(L)**: 카드 = 저장된 분석의 재실행. 보고서 md/html 은 민감 값 마스킹·이스케이프. (ADR 0009)
- **세션·레이트리밋·E2E(M)**: `auth_sessions`(jti) 서버 측 폐기, Redis 고정 윈도 레이트리밋, Playwright 3개(LLM 은 결정적 스텁). (ADR 0010)
- **평가(N)**: `app/eval/` 53문항 데이터셋·러너·CLI. 파이프라인 전체를 통과시켜 결과 집합 일치로 채점하고 위험 요청 차단률을 측정한다. 구현 중 검증기의 AND/OR 오거부 버그를 발견·수정했다. (ADR 0011)
- **비용·인젝션 방어(O)**: 사용자별 UTC 일일 토큰 상한(`llm_calls` 합산), 질문 태그 탈출 무력화. (ADR 0012)
- **프롬프트 개선(P, 이후)**: 저카디널리티·비민감 컬럼 값 포함(ADR 0013), 오늘 날짜(UTC)·그룹 수 집계 규칙 추가. 실모델 정확도는 `docs/eval/` 참고(단일 실행은 편차가 큼).

### 구현 현황: Phase 7 (배치 Q~S)
- **CI(Q)**: GitHub Actions `backend`(실제 PostgreSQL·Redis 서비스, lock 설치, ruff, pytest) · `frontend`(vitest, build) · `e2e`(compose + LLM 스텁 + Playwright chromium) · `image`(운영 이미지 스모크). 비밀값 없이 CI 전용 더미 값만 사용.
- **운영 이미지(R)**: `infra/Dockerfile` 3단계, 런타임 의존성만 lock 고정 설치, 비root. FastAPI 가 프론트 정적 빌드를 같은 origin 으로 서빙(쿠키·CSRF 모델 유지), production 에서 `/docs` 비활성화, 마이그레이션은 기동과 분리(`migrate` 1회). (ADR 0014)
- **브라우저 보안·프록시(S)**: 모든 응답에 CSP·nosniff·X-Frame-Options 등, 운영 HSTS. `X-Forwarded-For` 는 `FORWARDED_ALLOW_IPS` 의 프록시만 신뢰. (ADR 0015)
### 구현 현황: Phase 7 후반 (배치 U~AA)
- **AWS(U)**: Terraform — CloudFront(HTTPS) → VPC 오리진 → 내부 ALB → ECS Fargate(앱 + Redis 사이드카) → RDS PostgreSQL 17. 비밀은 write-only 인자로 state 에 남기지 않음, 배포는 수동 GitHub Actions(OIDC). 실제 `apply` 는 미실행. (ADR 0016, `docs/deploy-aws.md`)
- **API 타입 자동 생성(V)**: `api.d.ts` 를 OpenAPI 에서 생성, CI 가 불일치 검사.
- **Workspace DB 롤(W)**: Workspace 마다 `qp_ws_<hex>` 롤, 실행기가 `SET LOCAL ROLE` → 검증기를 우회해도 다른 Workspace 테이블은 DB 가 거부. (ADR 0017)
- **리뷰·운영 보강(X~Z)**: 시연 시나리오, 아키텍처 리뷰(`docs/architecture-review.md`), 결과 바이트 상한, 중단된 실행 기록 정리, 프롬프트 파일 분리·내용 해시 버전 기록. (ADR 0018)
- **Query Planning(AD)**: 복합 질문만 분석 단계를 먼저 세워 SQL 생성에 힌트로 붙이고 응답·기록에 남긴다. (ADR 0019)
- **부하 테스트(AA)**: LLM 지연 스텁으로 동시 60건에서 앱 DB 풀 고갈 발견 → LLM 호출 전·인증 직후 읽기 트랜잭션 반환으로 해결, 동시 100건 무오류. (`docs/performance.md`)
- **미구현/후속**: 모델 2종 이상 비교(크레딧 충전 후), 다중 쿼리로의 질문 분해(단일 쿼리 계획까지는 ADR 0019), Langfuse(도입 안 함, ADR 0020), SSE 진행 스트리밍, 외부 PostgreSQL 연결, AWS 실제 배포(코드는 완료, ADR 0016).
