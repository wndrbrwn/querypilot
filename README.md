# QueryPilot

자연어로 질문하면 AI가 데이터 스키마를 이해하고 **SQL을 생성 → 검증 → 읽기 전용으로 실행**한 뒤, 표·차트·인사이트로 돌려주는 AI 데이터 분석 플랫폼입니다.
핵심은 "AI가 만든 SQL을 신뢰하지 않는 것"입니다. 검증기·읽기 전용 DB 롤·실행 제한이 LLM과 독립된 코드로 겹겹이 막고, 평가 데이터셋으로 정확도와 차단률을 측정합니다.

## 시연 영상

[![시연 영상 보기: 질문, 차트, 위험 요청 거절, 대시보드](docs/images/demo-thumb.jpg)](https://cdn.jsdelivr.net/gh/wndrbrwn/querypilot@7c785eb/docs/images/demo.webm)

<sub>이미지를 누르면 재생됩니다(자막 있음, 소리 없음). 실제 LLM 응답(NVIDIA Nemotron 3.5 Super VL 무료 모델)으로 촬영했고, AI 대기 구간만 빨리 감았습니다.</sub>

## 화면

![질문 화면: 인사이트, 실행된 SQL, 차트](docs/images/ask-1.png)

<table>
  <tr>
    <td width="50%"><img src="docs/images/dashboard.png" alt="대시보드: 저장한 분석을 카드로 재실행"></td>
    <td width="50%"><img src="docs/images/data.png" alt="데이터: 테이블 목록, 컬럼 통계, 미리보기"></td>
  </tr>
</table>

<sub>위 화면 이미지 3장은 샘플 이커머스 데이터로 캡처했습니다. 재현성을 위해 LLM 응답(SQL·인사이트 문장)은 고정 스텁이고, SQL 검증·실행·차트는 실제 동작입니다.</sub>

> 상태: Phase 7 진행 중 (CI·운영 이미지·보안 헤더·AWS Terraform 코드 완료, 실제 AWS 배포 전). 결정 기록은 [docs/adr](docs/adr/).

## 주요 기능

| 영역 | 내용 |
|---|---|
| 인증·Workspace | argon2, JWT httpOnly 쿠키 + 서버 측 세션 폐기, CSRF Origin 검사, owner/editor/viewer 역할, 비멤버는 404(존재 은닉) |
| 데이터 | 샘플 이커머스, CSV/XLSX 업로드(매직 바이트·zip bomb·수식 주입 방어), 컬럼 프로파일링, 민감 컬럼 탐지, 미리보기 |
| Text-to-SQL | LangGraph 워크플로(intent → generate → validate → execute → visualize → analyze), 검증 실패·실행 오류 시 최대 2회 자동 수정 |
| SQL 안전성 | SQLGlot 검증기(SELECT만·허용 테이블/컬럼/함수·LIMIT 강제·AST 재생성) + `query_reader` 읽기 전용 롤 + Workspace 별 DB 롤(`SET LOCAL ROLE`) + 읽기 전용 트랜잭션·타임아웃 |
| 분석 | 규칙 기반 차트 추천(Recharts), AI 인사이트, 분석 기록·즐겨찾기, CSV/XLSX 내보내기, 대시보드, Markdown/HTML 보고서 |
| 비용·남용 방어 | Redis 레이트리밋, 사용자별 일일 토큰 상한, 모든 LLM 호출 기록(토큰·지연·비용) |
| 평가 | 53문항 데이터셋(정확도·실행 성공률·위험 요청 차단률·지연·비용), 모델별 비교 리포트 |

## 아키텍처

```mermaid
flowchart LR
  U[사용자] --> FE[React + TS]
  FE -->|REST| API[FastAPI]
  API --> SVC[services]
  SVC --> G[LangGraph 워크플로]
  G --> LLM[LLM Provider<br/>OpenAI 호환]
  G --> V[SQL 검증기<br/>SQLGlot]
  V --> X[실행기<br/>읽기 전용 롤]
  X --> AD[(분석 DB<br/>ws_&lt;id&gt; schema)]
  SVC --> APP[(앱 DB<br/>사용자·기록·메타데이터)]
  API --> R[(Redis<br/>레이트리밋)]
```

- **앱 DB와 분석 DB를 논리 분리**하고, AI가 만든 SQL은 `query_reader` 롤로만 분석 DB에서 실행합니다. 앱 DB(사용자·인증)에는 접속 자체가 불가능합니다. ([ADR 0001](docs/adr/0001-separate-app-and-analytics-db.md), [0005](docs/adr/0005-sql-safety-and-execution.md))
- 업로드·샘플 데이터는 Workspace별 schema(`ws_<uuid>`)에 적재되어, 같은 SQL 엔진으로 조회됩니다.
- LLM 호출은 `app/llm/` 어댑터만 거치며, 모델·공급자는 환경변수로 교체합니다.

### 질문 처리 워크플로 (LangGraph)

```mermaid
flowchart LR
  Q([질문]) --> I[intent<br/>LLM]
  I -->|모호| C([되묻기])
  I --> G[generate<br/>LLM]
  G -->|SQL 없음| C
  G --> V[validate<br/>SQLGlot, 결정적]
  V -->|거부| G
  V --> E[execute<br/>query_reader, 결정적]
  E -->|실행 오류| G
  E --> VZ[visualize<br/>규칙 기반 차트]
  VZ --> A[analyze<br/>LLM 인사이트]
  A --> R([표·차트·인사이트])
```

SQL 생성은 최대 3회(최초 + 자동 수정 2회). 검증·실행 노드는 LLM 없이 동작하므로 모델이 속아도 안전 경로를 건너뛸 수 없습니다 ([ADR 0007](docs/adr/0007-langgraph-text-to-sql-workflow.md)).

### 배포·CI

```mermaid
flowchart LR
  subgraph CI[GitHub Actions]
    B[backend<br/>ruff · pytest<br/>실제 PG·Redis] --> E2E[e2e<br/>Playwright + LLM 스텁]
    F[frontend<br/>vitest · build] --> E2E
    B --> IMG[image<br/>운영 이미지 스모크]
    F --> IMG
  end
  subgraph RT[운영 컨테이너 · 비root]
    APP[FastAPI<br/>API + 프론트 정적 파일<br/>보안 헤더 · /docs 비공개]
  end
  M[migrate<br/>alembic 1회] --> APP
  APP --> PG[(PostgreSQL<br/>앱 DB · 분석 DB)]
  APP --> RD[(Redis)]
```

자세한 설계: [architecture](docs/architecture.md) · [security](docs/security.md) · [API](docs/api.md) · [아키텍처 리뷰](docs/architecture-review.md) · [면접 노트](docs/interview.md) · [시연 시나리오](docs/demo-script.md) · [부하 테스트](docs/performance.md) · [AWS 배포](docs/deploy-aws.md)

## 빠른 시작 (Windows, PowerShell)

필요: Docker Desktop, Node.js 20+.

```powershell
copy .env.example .env
```

`.env`에 비밀값을 채웁니다. 각각 32자 이상/16자 이상이어야 서버가 뜹니다 (`change-me*` 불가).

```powershell
$h = { -join ((1..32) | % { '{0:x2}' -f (Get-Random -Max 256) }) }
Add-Content .env ("`nJWT_SECRET_KEY=" + (& $h))
Add-Content .env ("`nQUERY_READER_PASSWORD=" + (& $h))
Add-Content .env ("`nREDIS_PASSWORD=" + (& $h))
```

`POSTGRES_PASSWORD`(`change-me-db`)도 임의 값으로 바꿉니다. AI 질문을 쓰려면 `.env`의 `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`을 설정합니다(없으면 질문 API만 503).

```powershell
function qp { docker compose --env-file .env -f infra/docker-compose.yml @args }
qp up --build -d
qp exec backend alembic upgrade head
cd frontend; npm install; npm run dev
```

브라우저에서 http://localhost:5173 → 가입 → Workspace 생성 → **샘플 불러오기** → 질문.

## 운영 이미지 (로컬 확인)

```powershell
docker compose --env-file .env -f infra/docker-compose.prod.yml up --build -d   # migrate 1회 → app, http://localhost:8080
docker compose --env-file .env -f infra/docker-compose.prod.yml down
```

프론트 정적 빌드를 FastAPI 가 같은 origin 으로 서빙하고, production 에서는 `/docs` 를 비활성화합니다(ADR 0014). CI(GitHub Actions)는 푸시마다 backend·frontend·e2e·운영 이미지 스모크를 실행합니다.

## 테스트

```powershell
qp exec backend pytest            # 실제 PostgreSQL·Redis 사용 (테스트 전용 DB, 이름이 _test 가 아니면 중단)
cd frontend; npm test; npm run build
npm run e2e:up; npm run e2e; npm run e2e:down   # Playwright (Edge 필요, LLM은 결정적 스텁)
# 5173 포트가 사용 중이면 먼저: $env:E2E_PORT = "5183"
```

## 평가

```powershell
# 하네스 점검: 정답 SQL을 그대로 돌려주는 오라클 (비용 0)
qp exec backend python -m app.eval run --provider oracle
# 실제 모델 (LLM_* 설정, 비용 발생). --repeat 로 비결정성 확인
qp exec backend python -m app.eval run --provider llm --label gpt-4o-mini --repeat 2
qp exec backend python -m app.eval compare eval_reports/a.json eval_reports/b.json
```

판정 기준과 한계는 [ADR 0011](docs/adr/0011-evaluation-harness.md), 기준선 리포트는 [docs/eval](docs/eval/).

## 구조

```
backend/   FastAPI · SQLAlchemy 2 · Alembic · LangGraph  (api → services → repositories → models)
frontend/  React · TypeScript · Vite · Tailwind v4 · TanStack Query · Recharts · Vitest · Playwright
infra/     Docker Compose(개발·e2e·운영 확인), 운영 Dockerfile
.github/   CI (backend · frontend · e2e · image)
docs/      architecture · security · api · adr/ · eval/
```

## 보안 주의

`.env`는 커밋하지 않습니다. LLM 키·DB 비밀번호는 환경변수로만 주입합니다. 취약점 모델과 한계는 [docs/security.md](docs/security.md)와 각 ADR의 "한계" 절에 정직하게 적었습니다.

## 라이선스

[MIT](LICENSE)
