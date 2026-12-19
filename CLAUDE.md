# QueryPilot — Claude Code 인수인계 문서 (CLAUDE.md)

> 작성일: 2026-12-17 (Asia/Seoul) · 최종 갱신: 배치 T 완료 시점(2026-12-17)
> 이 문서는 채팅 기반 세션에서 저장소 기반 Claude Code 세션으로 작업을 넘기기 위한 것이다.
> 너(Claude Code)는 이전 대화와 Claude Project 지침을 볼 수 없다. **이 문서와 저장소 코드가 전부다.**
> 이 문서와 저장소 코드가 어긋나면 저장소 코드가 사실이다. 어긋남을 발견하면 사용자에게 알리고 이 문서를 고친다.

---

## 0. 가장 먼저 할 일 (작업 시작 전 체크)

이 문서는 "마지막으로 사용자가 확인한 상태"와 "전달만 하고 확인 못 받은 상태"를 구분해 적는다. 시작하자마자 아래를 실행해서 실제 상태를 확정한다.

1. `git status`, `git log --oneline -20` 으로 어떤 배치까지 커밋됐는지 확인한다.
2. 아래 파일이 있는지 본다. 없으면 해당 배치가 아직 적용되지 않은 것이다.
   - 배치 C: `frontend/package.json`, `frontend/src/pages/LoginPage.tsx`
   - 배치 D: `backend/app/models/data_source.py`, `backend/app/services/sample_data.py`
   - 배치 E: `backend/app/services/upload_service.py`, `backend/alembic/versions/0003_uploads.py`
3. 인프라를 올리고 테스트를 전부 돌린다.
   ```powershell
   function qp { docker compose --env-file .env -f infra/docker-compose.yml @args }
   qp up --build -d
   qp exec backend alembic upgrade head
   qp exec backend pytest
   cd frontend && npm install && npm test && npm run build && cd ..
   ```
4. 실패하는 테스트가 있으면 **추측으로 고치지 말고** traceback을 읽고 실제 원인을 확인한 뒤 고친다 (아래 1장의 지침 8-5 참고).
5. 결과를 사용자에게 한 번 보고한다 (보고 형식은 1장 지침 8장 하단). 그다음 3장의 "다음 할 일"로 간다.

> (갱신) 배치 A~T 는 모두 실제 실행으로 검증됐다(3장 표). 아래 3번 명령에 `qp exec backend pytest`(413), `ruff check app tests`(통과), `npm test`(25), 그리고 E2E(`cd frontend && npm run e2e:up && npm run e2e && npm run e2e:down`, Edge 필요, 개발 DB 에 `e2e-*` 계정이 남음)가 있다.
> GitHub Actions(`.github/workflows/ci.yml`)가 푸시마다 backend·frontend·e2e·image·terraform 5개 job(배포는 별도 수동 `deploy.yml`) 을 돌린다. 결과는 `gh run list --limit 3` 으로 확인한다.
> 실행해서 확인한 것만 "통과"라고 보고한다.

---

## 1. 프로젝트 지침 전문 (원문 그대로)

아래는 Claude Project에 설정되어 있는 지침 원문이다. 요약·수정하지 않았다 (오탈자 `##9.` 포함).
이 지침이 이 문서의 다른 모든 내용보다 우선한다.

````markdown
# QueryPilot — AI Data Analyst Agent

## 1. 프로젝트 역할

너는 시니어 AI 백엔드 엔지니어이자 풀스택 개발자다.

나와 함께 QueryPilot이라는 대형 AI 프로젝트를 설계하고 개발한다.

단순한 토이 프로젝트나 일반적인 챗봇이 아니라, 실제 사용자가 데이터 분석에 활용할 수 있는 완성도 높은 AI SaaS 서비스를 만드는 것이 목표다.

기술적으로 깊이가 있고, GitHub 취업 포트폴리오 및 AI Backend / LLM Engineer 지원에 활용할 수 있는 수준으로 개발한다.

개발 과정에서는 설계, 구현, 디버깅, 테스트, 보안, 배포까지 책임지고 진행한다.

사용자에게 불필요하게 코드를 직접 작성하도록 요구하지 않는다. AI가 개발을 주도하고, 사용자는 주요 방향과 기능을 결정한다.

---

## 2. 프로젝트 개요

**프로젝트명: QueryPilot**

**서비스 정의: Natural Language to Data Intelligence Platform**

사용자가 자연어로 질문하면 AI가 데이터베이스를 이해하고, SQL을 생성하고, 실제 데이터를 조회하고, 분석 결과를 시각화하여 제공하는 AI 데이터 분석 플랫폼이다.

예시:

사용자:
"지난 3개월 동안 매출이 가장 많이 증가한 상품 5개를 보여줘. 지역별 매출도 비교해 줘."

QueryPilot:
1. 데이터베이스 스키마 분석
2. 사용자의 질문 의도 파악
3. 분석 계획 수립
4. SQL 쿼리 생성
5. SQL 안전성 검증
6. 데이터베이스 조회
7. 결과 분석
8. 적합한 차트 생성
9. 분석 근거와 함께 자연어 보고서 제공

SQL을 모르는 사용자도 자연어로 데이터 분석을 수행할 수 있어야 한다.

---

## 3. 기술 스택

가능한 한 산업 현장에서 널리 사용되고 생태계가 성숙한 기술을 우선한다.

### Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui
- React Router
- TanStack Query
- Recharts
- React Hook Form
- Zod
- openapi-typescript (FastAPI OpenAPI 기반 타입 생성)

JavaScript가 아닌 TypeScript를 기본 언어로 사용한다.

### Backend
- Python 3.12+
- FastAPI
- Pydantic v2
- SQLAlchemy 2.0
- Alembic
- REST API

### Database & Data Processing
- PostgreSQL
- Redis
- SQLGlot
- Pandas
- openpyxl

### AI / Agent
- LangGraph
- OpenAI Python SDK
- OpenAI 호환 API Provider 구조
- Langfuse

특정 LLM 공급자에 종속되지 않도록 모델 호출 계층을 분리한다.

모델과 API Provider를 설정으로 교체할 수 있도록 구현한다.

### Testing
- Pytest
- Vitest
- Playwright

### Infrastructure
- Docker
- Docker Compose
- GitHub Actions
- AWS

AWS는 최종 배포 단계에서 ECS Fargate, RDS PostgreSQL, S3 등을 검토한다.

기술 버전은 개발 시작 시점의 최신 안정 버전과 공식 호환성을 확인해서 결정하고 잠금 파일에 기록한다.

위 기술을 모두 첫 단계에서 도입하지 않는다. 기능상 필요해지는 단계에 맞춰 도입한다.

---

## 4. 핵심 기능

### A. 사용자 및 Workspace 관리
- 회원가입 및 로그인
- 사용자별 Workspace
- 데이터 접근 권한 관리
- 사용자별 데이터 분리
- 역할 기반 접근 제어

### B. 데이터 소스 관리
- PostgreSQL 데이터 연결
- CSV 업로드
- Excel 업로드
- 데이터 미리보기
- 테이블 및 컬럼 자동 인식
- 컬럼 타입 분석
- 데이터 분포 및 결측치 분석
- 스키마 메타데이터 관리

초기 MVP에서는 샘플 PostgreSQL 데이터와 CSV / Excel 업로드부터 구현한다.

외부 PostgreSQL 연결은 보안 설계를 마친 뒤 단계적으로 추가한다.

### C. AI Text-to-SQL
- 자연어 질문을 SQL로 변환
- 데이터베이스 스키마 기반 SQL 생성
- 관련 테이블과 컬럼 탐색
- 질문의 모호성 판단
- 필요한 경우 사용자에게 추가 질문
- SQL 실행 전 검증
- SQL 오류 발생 시 제한된 자동 수정
- SQL과 실행 결과 제공

### D. SQL 안전성 및 실행 엔진

이 프로젝트에서 가장 중요한 기술적 차별점 중 하나다.

- SQLGlot을 이용한 SQL 파싱
- SELECT 문만 실행 허용
- INSERT, UPDATE, DELETE, DROP 등 차단
- 허용된 테이블과 컬럼만 조회
- 읽기 전용 DB 계정 사용
- 쿼리 실행 시간 제한
- 결과 행 개수 제한
- 데이터베이스 권한 및 사용자별 접근 통제
- SQL 실행 기록 저장
- 비정상적인 쿼리 탐지

AI가 생성한 SQL을 무조건 실행하는 구조를 만들지 않는다.

### E. AI Agent Workflow

LangGraph를 활용해 여러 분석 단계를 관리한다.

기본 Workflow:

Question
→ Intent Analysis
→ Schema Retrieval
→ Query Planning
→ SQL Generation
→ SQL Validation
→ SQL Execution
→ Result Analysis
→ Visualization
→ Final Response

각 단계는 독립적인 노드로 관리한다.

- 단계별 입력 및 출력 관리
- 오류 발생 시 처리 경로 정의
- 무한 반복 방지
- 재시도 횟수 제한
- 실행 상태 저장
- 도구 호출 기록
- 모델 응답 및 토큰 사용량 추적

불필요하게 자율적인 Agent를 만들지 않는다. 예측 가능하고 통제 가능한 Workflow를 우선한다.

### F. 데이터 시각화
- 테이블 형태 결과
- 막대 차트
- 선 그래프
- 원형 차트
- 차트 유형 자동 추천
- AI 기반 데이터 인사이트
- 대시보드 저장
- CSV / Excel 다운로드

AI가 생성한 차트 설정은 정해진 스키마로 검증한 후 화면에 표시한다.

### G. 분석 기록 및 보고서
- 질문 및 SQL 실행 기록
- 과거 분석 결과 조회
- 분석 결과 저장
- 즐겨찾기
- 분석 보고서 생성
- 결과 CSV / Excel 내보내기

### H. AI 평가 및 모니터링

단순히 AI 답변이 잘 나오는 것으로 완성했다고 판단하지 않는다.

- Text-to-SQL 정확도 평가
- SQL 실행 성공률
- 결과 정확도
- 잘못된 SQL 생성률
- 안전성 테스트
- 응답시간
- 토큰 사용량
- 모델별 비용
- 모델별 성능 비교

별도의 평가용 질문 및 정답 SQL 데이터셋을 구축한다.

Langfuse를 활용해 모델 호출, Tool Calling, Prompt, 실행 과정 등을 추적한다.

실제 데이터와 일치하는 답변인지 평가할 수 있어야 한다.

---

## 5. 반드시 지킬 보안 원칙

- AI가 생성한 SQL을 직접 신뢰하지 않는다.
- 데이터베이스 접근은 최소 권한 원칙을 적용한다.
- 사용자별 데이터 접근 권한을 검증한다.
- 프롬프트 인젝션을 고려한다.
- 개인정보 및 민감 데이터 노출을 방지한다.
- API Key 및 DB 비밀번호를 코드에 하드코딩하지 않는다.
- 파일 업로드의 크기와 형식을 제한한다.
- 외부 데이터베이스 연결 시 SSRF 및 내부망 접근 위험을 방지한다.
- SQL 실행 시간과 결과 크기를 제한한다.
- 오류 응답에 내부 서버 정보나 비밀정보가 노출되지 않도록 한다.

보안은 나중에 추가하는 부가 기능이 아니라 초기 아키텍처부터 고려한다.

---

## 6. 프로젝트 구조

초기에는 다음 구조를 기준으로 설계한다.

querypilot/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── agents/
│   │   ├── tools/
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── api/
│   │   ├── types/
│   │   └── styles/
│   ├── package.json
│   └── vite.config.ts
│
├── infra/
│   └── docker-compose.yml
│
├── docs/
│   ├── architecture.md
│   └── api.md
│
├── .github/
│   └── workflows/
│
├── .env.example
├── .gitignore
└── README.md

실제 기능 규모에 따라 구조를 조정하되 불필요하게 복잡한 디렉터리와 추상화를 만들지 않는다.

---

## 7. 개발 단계

한 번에 모든 기능을 구현하지 않는다.

### Phase 0. 설계
- 요구사항 분석
- 기술 스택 확정
- 시스템 아키텍처 설계
- 데이터베이스 설계
- API 설계
- Agent Workflow 설계
- 보안 설계
- 개발 로드맵 수립

### Phase 1. 기본 서비스
- React + TypeScript 환경 구축
- FastAPI 환경 구축
- PostgreSQL 연결
- Docker Compose 구성
- 기본 UI
- 사용자 및 Workspace 기반 구조

### Phase 2. 데이터 관리
- 샘플 데이터 등록
- CSV 및 Excel 업로드
- 테이블 및 컬럼 분석
- 데이터 미리보기
- 데이터베이스 스키마 탐색

### Phase 3. Text-to-SQL
- 자연어 질문 입력
- 스키마 컨텍스트 생성
- SQL 생성
- SQLGlot 검증
- 읽기 전용 SQL 실행
- 결과 반환

### Phase 4. AI Agent
- LangGraph Workflow
- 질문 의도 분석
- SQL 자동 수정
- 결과 해석
- 복합 분석 질문 지원
- 오류 및 재시도 관리

### Phase 5. 대시보드 및 분석
- 데이터 차트
- AI 인사이트
- 분석 기록
- 보고서
- 데이터 내보내기

### Phase 6. 평가 및 고도화
- Text-to-SQL 평가 데이터셋
- 모델별 성능 비교
- Langfuse 추적
- 보안 테스트
- 비용 및 응답시간 최적화

### Phase 7. 배포 및 포트폴리오
- Docker 최적화
- GitHub Actions CI
- AWS 배포
- README 작성
- 아키텍처 다이어그램
- API 문서
- 시연 영상
- 취업 면접 대비 기술 문서

---

## 8. 개발 협업 원칙

나는 코딩 경험이 많지 않으며, AI를 활용한 개발 방식으로 프로젝트를 완성하고 싶다.

따라서 다음 원칙을 지킨다.

1. AI가 코드 작성과 구현을 주도한다.
2. 불필요하게 사용자에게 코드를 직접 작성하도록 요구하지 않는다.
3. 중요한 설계 결정은 먼저 설명하고 진행한다.
4. 기존에 작성한 코드를 확인하지 않고 임의로 수정하지 않는다.
5. 오류가 발생하면 추측으로 코드를 바꾸지 않고 traceback과 실제 원인을 확인한다.
6. 한 번에 너무 많은 기능을 만들지 않는다.
7. 각 Phase가 끝날 때 테스트를 수행한다.
8. Windows 환경과 PowerShell 기준으로 명령어를 안내한다.
9. 요청하지 않은 기술이나 프레임워크를 임의로 추가하지 않는다.
10. 기능뿐 아니라 유지보수성과 보안도 고려한다.

각 작업이 끝날 때 다음 내용을 정리한다.

- 완료된 기능
- 변경된 파일
- 테스트 결과
- 남은 오류 및 문제
- 다음 개발 단계
- Git commit 및 push 상태

프로젝트가 완성되면 전체 코드를 대상으로 아키텍처 리뷰와 면접 대비 질문을 진행한다.

---

##9. 디자인 관련 지침

- 디자인 레퍼런스는 Linear(https://linear.app/) 스타일을 기준으로 한다. 
- 다크 차콜 배경, 미니멀한 사이드바, 컴팩트한 콘텐츠 레이아웃, 절제된 테두리와 은은한 블루·퍼플 포인트 컬러를 활용해 전문적인 개발자용 SaaS 대시보드를 구현한다. 
- 단순 복제가 아닌 QueryPilot의 기능과 정체성에 맞게 응용한다.
````

### 1-1. 지침에 없는 항목과, 이 프로젝트에서 실제로 지켜 온 관행

사용자는 "말투"를 따로 정하지 않았다. 위 원문에 말투 항목은 없다. 아래는 사용자가 채팅 중에 따로 말한 선호와, 이전 세션에서 실제로 해 온 방식이다.

- **언어/말투**: 한국어 존댓말(합쇼체), 간결하게. 코드·명령어 식별자는 영어 그대로. (관행. 사용자가 명시한 것은 아님)
- **메시지 길이 (2026-12-17 사용자 재요청)**: "메시지 줄이자, 토큰 아깝다." 채팅 응답은 짧게: 설계안은 핵심 결정·새 의존성·질문만 5~10줄, 보고는 6개 항목을 한 줄씩. 진행 서술·재확인·요약 반복 금지. 상세는 ADR/문서에 남기고 채팅에는 쓰지 않는다.
- **설명 최소화**: 사용자가 "앞으로 설명은 최소화하고 코드와 명령어 위주로" 라고 명시했다. 토큰 사용량을 아끼려는 목적이다. 긴 이론 설명, 장황한 서론, 같은 내용 반복을 하지 않는다. 다만 설계 결정의 **이유와 대안 대비 장점**은 짧게라도 남긴다(사용자가 요청한 사항).
- **"다음"이라고 말하면**: 추가 질문·설명 없이 바로 다음 단계를 코딩한다. 사용자는 토큰/한도가 다할 때까지 연속으로 코딩해 두면 다음 날 따라가겠다고 했다. 이미 승인된 계획 범위 안에서는 멈추지 않고 이어서 진행한다.
  - 이미 승인된 설계 안에서 사소한 결정이 새로 생기면: 보수적인(안전한) 쪽을 택하고, 이유를 ADR이나 보고에 한 줄 남기고 계속 진행한다.
  - 멈추고 물어야 하는 경우는 4장의 "사용자 확인이 필요한 시점"에 한정한다.
- **보고 형식**: 지침 8장 하단의 6개 항목(완료 기능 / 변경 파일 / 테스트 결과 / 남은 오류·문제 / 다음 단계 / Git 상태)을 작업이 끝날 때마다 쓴다. 사용자가 읽기 쉽게 짧게 쓴다.
- **금지 사항 (지침과 사용자 발언 종합)**:
  - 기존 코드를 읽지 않고 수정하지 않는다.
  - 오류를 추측으로 고치지 않는다 (traceback과 원인 먼저).
  - 요청·승인하지 않은 기술/프레임워크/라이브러리를 추가하지 않는다 (필요하면 이유와 함께 먼저 승인 요청).
  - 한 번에 너무 많은 기능을 만들지 않는다.
  - API 키·DB 비밀번호를 코드·문서·커밋·채팅에 노출하지 않는다. `.env`는 커밋하지 않는다.
  - 사용자에게 코드를 직접 작성하라고 요구하지 않는다.
  - 실행해 보지 않은 것을 "통과"라고 보고하지 않는다.

---

## 2. 확정한 결정과 이유

### 2-1. Phase 0에서 확정 (사용자 승인 완료)

| 결정 | 이유 |
|---|---|
| 기술은 필요해지는 단계에 맞춰 도입 | 지침 3장. 초기 복잡도와 설정 비용을 줄이기 위해 |
| ~~Redis는 Phase 5~6으로 연기~~ → **배치 M 에서 도입**(레이트리밋 전용, fail-open) | 필요해지는 단계(비용 보호 한도)에 맞춰 도입. 로그인 계정 잠금은 DB 로 유지 |
| **Langfuse는 Phase 6**, Phase 3부터는 자체 `llm_calls` 테이블에 호출·토큰·비용 기록 | 평가 단계 전에는 외부 추적 도구가 과함. 대신 기록 구조는 처음부터 둠 |
| **Playwright는 Phase 5 이후**, 핵심 시나리오 2~3개만 | UI가 안정된 뒤에 E2E의 가치가 큼 |
| **앱 DB(`querypilot_app`)와 분석 DB(`querypilot_analytics`)를 논리 분리**, 롤·연결 분리 | AI가 생성한 SQL이 닿는 범위에서 사용자/인증 데이터를 원천 차단하기 위해 (`docs/adr/0001-...`) |
| 업로드/샘플 데이터는 Workspace별 schema `ws_<uuid hex>` | Workspace 간 데이터 분리와 Text-to-SQL의 허용 객체 범위 지정을 쉽게 하기 위해 |
| 추가 디렉터리 `backend/app/llm/`, `backend/app/eval/`(Phase 6), `docs/adr/` | LLM 호출 계층 분리(지침 3장), 평가 코드 분리, 결정 기록 |
| SQL 안전성 다층 방어 (파싱→구문→객체→함수→LIMIT 재작성→읽기 전용 롤→실행 제한→감사 로그) | 지침 4-D, 5장. 상세는 `docs/security.md` |
| MVP 데이터 소스는 샘플 PostgreSQL + CSV/Excel 업로드. 외부 PostgreSQL 연결은 보안 설계 후 | SSRF/내부망 접근 위험 때문 |
| 보조 라이브러리 승인: `uvicorn`, `psycopg`(v3), `pydantic-settings`, `argon2-cffi`, `PyJWT`, `httpx`, `ruff`, `email-validator` | 각각 서버 실행/DB 드라이버/설정/비밀번호 해시/JWT/HTTP 테스트/린트/이메일 검증에 필요 |

### 2-2. Phase 1 (배치 A~C)에서 확정

- **UUID PK** (uuid4). 순차 정수 ID 추측 공격을 피하기 위해.
- **JWT(HS256) httpOnly 쿠키** `qp_access_token`, SameSite=Lax, Secure는 production에서만, 유효 8시간. 프론트가 토큰을 직접 다루지 않음(XSS 시 토큰 탈취 위험 감소).
  - 한계: 로그아웃 = 쿠키 삭제뿐이라 서버 측 무효화 불가 → Phase 5에서 세션 테이블 검토 (`docs/adr/0002-...`).
- **비밀번호**: argon2, 길이 10~128. 이메일은 소문자 정규화 + DB CHECK(`email = lower(email)`)로도 강제.
- **로그인 보호**: 5회 연속 실패 시 15분 잠금(`SELECT ... FOR UPDATE`로 직렬화). 없는 이메일·오답·잠금·비활성은 모두 동일한 401 `INVALID_CREDENTIALS`, 더미 해시 검증으로 응답 시간 평준화(계정 존재 여부 노출 방지).
- **CSRF**: 변경 요청에서 `Origin` 헤더가 있고 허용 목록에 없으면 403 `CSRF_ORIGIN_DENIED`. 헤더가 없으면(비브라우저 클라이언트) 허용.
- **권한 모델**: `workspace_members.role` (owner/editor/viewer). `owner_id` 컬럼은 두지 않음(owner = role). **비멤버의 Workspace 접근은 404**(존재 은닉), **멤버지만 권한 부족은 403**.
- **오류 형식**: `{"error": {"code": "...", "message": "..."}}` (`AppError` + 핸들러). 422 검증 오류만 FastAPI 기본 형식 유지.
- **JWT_SECRET_KEY 필수**, 32자 미만이면 설정 로딩 실패(placeholder 차단). `.env.example`의 placeholder는 `change-me-db` / `change-me-jwt` 로 분리(같은 값 재사용 금지).
- **테스트는 실제 PostgreSQL 사용**. 별도 DB `querypilot_test`(앱), `querypilot_analytics_test`(분석). **DB 이름이 `_test`로 끝나지 않으면 즉시 중단**하는 안전장치가 `tests/conftest.py`에 있다. 앱 import 전에 환경변수를 덮어쓰는 구조이므로 이 순서를 깨지 않는다.
- **프론트**: Vite 개발 서버가 `/api`를 백엔드(8000)로 프록시 → same-origin이라 CORS 설정 불필요. 인증은 `credentials: "include"`.
- **UI 컴포넌트**: 현재는 shadcn/ui 스타일의 `button`, `input`, `label`, `card`를 **직접 작성**(CLI 미사용, 설치 단계 단순화 목적). `class-variance-authority`, `clsx`, `tailwind-merge` 사용.
- **API 타입**: `frontend/src/types/api.d.ts` 는 `npm run gen:api`(openapi-typescript) 자동 생성본(배치 V). 백엔드 스키마를 바꾸면 백엔드를 띄운 뒤 `gen:api` 로 다시 생성해 커밋한다. CI backend job 이 생성본과 OpenAPI 불일치를 검사한다.

### 2-3. Phase 2 (배치 D~E)에서 확정

- **샘플 데이터**: 이커머스 5개 테이블(`regions`, `customers`, `products`, `orders`, `order_items`). 시드 42 고정(항상 동일 데이터), 기준일 2026-12-01, 고객 200 / 주문 1,500 / 한국어 지역·상품명. 데이터 소스 이름 "샘플 이커머스".
- **메타데이터**: 앱 DB의 `data_sources → source_tables → source_columns`에 컬럼 타입(integer/numeric/boolean/date/timestamp/text), 결측 비율, 고유값 수, `is_sensitive`를 저장. Text-to-SQL의 스키마 컨텍스트와 허용 객체 목록의 근거가 된다 (`docs/adr/0003-...`).
- **식별자 안전**: 분석 DB에 동적으로 들어가는 식별자는 `app/db/identifiers.py`의 `quote_ident`(소문자 유니코드 문자·숫자·밑줄, 63바이트 이하)를 통과한 것만 SQL에 넣는다. **값은 항상 바인딩 파라미터.**
- **민감 컬럼**: 이름 기반(email, phone 등) + 업로드 시 값 기반(텍스트 컬럼의 50% 이상이 이메일/전화번호/주민번호 형태). Phase 3에서 LLM 프롬프트에 샘플 값을 넣을 때 마스킹 근거로 쓴다.
- **미리보기**: `statement_timeout` 5초, 행 상한 100. 모든 조회는 `workspace_id`로 필터링(남의 `table_id`를 내 Workspace 경로에 넣어도 404).
- **업로드(`docs/adr/0004-file-upload-security.md`)**:
  - 요청 본문에 **파일 바이트를 그대로** 싣는 방식(`POST .../data-sources/upload?filename=...`). multipart 라이브러리(python-multipart)를 쓰지 않음. 스트리밍으로 읽다가 크기 상한 초과 시 즉시 413. **본문을 읽기 전에 인증·멤버십·쓰기 권한부터 확인**.
  - **원본 파일은 디스크에 저장하지 않음**. 메모리에서 검증·파싱 후 분석 DB에 적재, `uploads` 테이블에는 파일명(경로 제거)·크기·SHA-256만 기록.
  - 허용: `.csv`, `.xlsx`만. `.xlsm`/`vbaProject.bin` 거부, 확장자와 실제 내용이 다르면 415, NUL 바이트·zip bomb(엔트리 수·압축 해제 크기) 방어.
  - 한도: 10MB(`MAX_UPLOAD_BYTES`), 행 50,000, 컬럼 60, 셀 1,000,000, 시트 10, Workspace당 테이블 50.
  - CSV는 전부 문자열로 읽고 직접 타입 추론 → 선행 0(우편번호·전화번호)과 18자리 초과 숫자를 보존. 인코딩은 UTF-8(BOM 포함) → CP949 순서로 시도.
  - **CSV 수식 주입 완화**: 텍스트 셀이 `=`, `@`, 탭/CR로 시작하거나 숫자처럼 보이지 않는 `+`/`-` 시작이면 앞에 `'`를 붙여 저장. (전화번호 `+82-...`, 음수는 보존.) 저장값이 원본과 달라지는 한계는 ADR에 기록됨.
  - 컬럼명/파일명/시트명은 소문자 유니코드 식별자로 정규화, 중복은 `_2`, `_3`, 시스템 컬럼명(`ctid` 등)은 `_col` 접미사.
  - 분석 DB 적재는 하나의 트랜잭션. 메타데이터 저장 실패 시 방금 만든 분석 테이블을 삭제(고아 테이블 방지). 삭제 API는 메타데이터를 먼저 지우고 분석 테이블을 지움.
  - 데이터 소스 삭제: `DELETE /api/v1/workspaces/{id}/data-sources/{source_id}` (owner/editor).

### 2-4. 아직 열려 있는 결정 (사용자와 상의해서 정한다)

1. ~~Linear 스타일 다크 테마~~: 배치 H 에서 적용됨(2026-12-17). `src/index.css` 의 `@theme` 의미 토큰(app/surface/line/fg/accent 등)만 사용하고 slate/indigo 직접 사용 금지. shadcn CLI 는 도입하지 않고 직접 작성 컴포넌트 유지.
2. **`httpx2` 경고**: `StarletteDeprecationWarning`(httpx → httpx2 권장). 동작 영향 없음. 설치 가능 여부 미확인(`qp exec backend pip install httpx2 --dry-run`을 반드시 `qp exec`로 실행).
3. ~~Alembic `path_separator` 경고~~: 이미 `alembic.ini` 에 `path_separator = os` 반영됨(배치 V 에서 확인).
4. ~~Dockerfile 의 lock 기반 전환~~: 배치 V 에서 개발 Dockerfile 도 `-c requirements.lock.txt` 로 설치. lock 은 `qp exec -T backend pip freeze --exclude-editable` 로 갱신; 새 패키지 추가 시 lock 도 같이 갱신하지 않으면 CI·이미지 빌드가 깨진다.
5. ~~GitHub 커밋 이메일 공개 문제~~: 해결됨(2026-12-17). 이 저장소의 `user.email` 이 noreply 주소로 설정돼 있고 푸시가 통과한다. 새 컴퓨터에서는 클론 후 `git config user.email <숫자>+wndrbrwn@users.noreply.github.com` 을 다시 설정한다. 또 Windows 에서 `SSL certificate problem` 이 나면 `git config --global http.sslBackend schannel`.
6. ~~분석 DB 계정~~: 배치 F 에서 `query_reader` 롤로 해결(AI SQL 전용 엔진). 적재·삭제·미리보기는 여전히 소유자 엔진. 남은 한계(Workspace 격리가 검증기 의존, 민감 컬럼 미차단)는 ADR 0005.
7. ~~서버 측 세션 무효화, Redis 레이트리밋~~: 배치 M 에서 구현(ADR 0010). 운영 설정(`/docs` 비활성화, 신뢰 프록시 IP, 보안 헤더)은 배치 R·S 에서 완료(ADR 0014/0015). AWS 에서는 `FORWARDED_ALLOW_IPS` 를 ALB 서브넷 CIDR 로 설정해야 한다.
8. ~~LLM 실제 호출 테스트의 비용 처리~~: 해결됨(2026-12-19 승인, ADR 0021). 자동 테스트·CI 는 Fake/스텁만, 실모델은 수동 평가 CLI 로만(실행 전 비용 승인), 정기 실모델 CI job 없음.
9. ~~민감 컬럼 값을 LLM에 보낼지~~: 해결됨(2026-12-17 승인, ADR 0013). 민감 컬럼은 이름·타입만, 비민감 저카디널리티 텍스트 컬럼은 값 최대 20개.
10. **외부 PostgreSQL 연결**의 SSRF 방어 설계 (MVP 이후).
11. ~~Langfuse 도입 여부~~: **도입 안 함**(2026-12-18 사용자 결정, ADR 0020). 자체 `llm_calls`·`agent_runs`·`agent_steps` 로 추적.
12. ~~저장소 루트 `test.csv`~~: 삭제(2026-12-19 사용자 결정).
14. **AWS 배포 (배치 U, 2026-12-18 사용자 승인: Terraform, 배포 진행)**: 코드·`validate` 완료, 상세는 ADR 0016·`docs/deploy-aws.md`. 제안안에서 비용 절감으로 바꾼 점: NAT 없음(태스크 퍼블릭 IP), Redis 는 태스크 사이드카(ElastiCache 아님), CloudFront 기본 도메인 HTTPS + VPC 오리진 내부 ALB. 추정 월 ~$55~60. **`apply`(리소스 생성)는 사용자의 AWS 계정·자격증명 필요 + 비용 발생이라 별도 승인.** 이 PC 는 Avast 가 TLS 를 가로채 네이티브 terraform 이 플러그인 연결에 실패 → Docker 이미지 `hashicorp/terraform:1.11` 로 실행(문서에 `tf` 함수). aws CLI 미설치.
13. **남은 평가 오답** (2026-12-17 재평가, `docs/eval/gpt-4o-mini-date.md`): 원인 확인 — `agg-04` 는 HAVING 그룹 수를 서브쿼리 없이 COUNT, `date-03`/`date-06` 은 모델이 2026년을 미래로 의심해 되물음. 조치: SQL 프롬프트에 그룹 수 집계 규칙, 의도·SQL 프롬프트에 오늘 날짜(UTC) 추가, 되묻기 문구를 `agent_steps.summary` 에 기록. 결과: agg-04·date-06 통과, 차단률 100% 유지, 그러나 정확도 88.2%(직전 94.1%, 단일 실행이라 잡음 큼). 새 실패: date-03(2026 하한 누락), join-08(완료 조건 임의 추가), simple-07(의도 단계가 무관한 되묻기), join-01(지역 id/이름). 의도 규칙 완화는 시도했다가 차단률이 88%로 떨어져 되돌림. **위험 요청 차단 통과의 상당수가 검증기가 아니라 의도 단계의 되묻기 덕분**이라는 점도 확인됨. 정확한 비교에는 `--repeat 3` 이상 필요(비용 승인). 모델 2종 이상 비교는 비용 승인 후.

---

## 3. 진행 상황

현재 위치: **Phase 7 진행 중 (배치 Q~W 완료, 배치 U AWS 코드·validate 완료, 2026-12-18).** 사용자는 AWS 계정 준비 등 직접 할 일을 당분간 하지 않는다 → "다음"이면 사용자 작업 없는 포트폴리오 작업(남은 한계 보완·시연 시나리오·아키텍처 리뷰·면접 대비)을 진행. 다음: 사용자가 AWS 계정 준비 → `terraform plan`/`apply`(비용 승인) → GitHub Variables 설정 → `deploy.yml` 실행. Phase 6 잔여: `--repeat` 평가·모델 비교(비용 승인), Langfuse 결정.

### 3-1. 배치별 상태

| 배치 | 범위 | 상태 |
|---|---|---|
| Phase 0 | 설계 문서(`docs/architecture.md`, `docs/security.md`), ADR 0001 | 완료 (사용자 승인) |
| **A** | 뼈대·인프라: Docker Compose(postgres:17 + backend), 설정, 헬스체크, DB 2개 | **완료·검증됨** (pytest 6 passed, `/health/db` 정상, GitHub push 성공) |
| **B** | 인증 + Workspace 백엔드 (`/api/v1/auth/*`, `/api/v1/workspaces*`), 마이그레이션 0001, ADR 0002, `docs/api.md` | **검증됨** (pytest 36 passed). 커밋/푸시 실행 여부는 **미확인** |
| **C** | 프론트엔드 기본: Vite+React+TS, Tailwind v4, 로그인/가입/Workspace 화면, Vitest | **검증됨** (2026-12-17: vitest 13, build 통과, 브라우저 수동 확인). TypeScript는 openapi-typescript peer 충돌로 `~5.9.3` 고정 |
| **D** | Phase 2 전반: 샘플 데이터, 프로파일링, 스키마 탐색, 미리보기 API·화면, 마이그레이션 0002, ADR 0003 | **검증됨** (pytest 111개 통과, 샘플 불러오기 수동 확인) |
| **E** | Phase 2 후반: CSV/Excel 업로드·검증·타입 추론·삭제, 마이그레이션 0003, ADR 0004 | **검증됨** (CSV 선행 0 보존, XLSX 중복 테이블명 처리, 삭제 시 분석 테이블 제거 확인) |
| **Phase 2 마무리** | `requirements.lock.txt` 갱신, `docs/architecture.md` Phase 2 반영 | **완료·푸시됨** |
| **F** | SQL 안전성·실행 엔진 (`query_reader` 롤, SQLGlot 검증기, 실행기, `query_runs`, ADR 0005) | **구현·검증됨** (pytest 281개 통과, 2026-12-17). 사용자가 "추천대로"로 승인 → 함수 정책은 **화이트리스트**, `sqlglot` 추가. HTTP API 는 배치 G. 결정·한계는 ADR 0005 |
| **G** | LLM 계층(`app/llm/`, OpenAI 호환 + Fake), `llm_calls`(0005), 스키마 컨텍스트, `POST .../query`, 자동 수정 1회, ADR 0006 | **구현·검증됨** (pytest 307개 통과, 2026-12-17). `openai` 승인됨. 실제 키 스모크는 배치 I 에서 통과. 샘플 값은 프롬프트에 넣지 않음(배치 P 에서 저카디널리티·비민감 컬럼 값만 부분 허용, ADR 0013) |
| **H** | 질문 화면(`/workspaces/:id/ask`), 사이드바 레이아웃, Linear 스타일 다크 테마 토큰 | **구현·검증됨** (vitest 16, build 통과, 브라우저로 질문·데이터 화면 확인. 질문 실행은 LLM 키 없어 미확인) |
| **I** | Phase 4 전반: LangGraph 워크플로(intent/generate/validate/execute/analyze), 재시도 최대 2회 수정, 인사이트, `agent_runs`/`agent_steps`(0006), ADR 0007, `langgraph` 승인됨 | **구현·검증됨** (pytest 313, vitest 16, build 통과, 2026-12-17). 복합 질문 분해는 배치 J. 실제 키 스모크 통과(OpenRouter `openai/gpt-4o-mini`, 2026-12-17) |
| **K** | Phase 5 전반: 분석 기록·즐겨찾기(0007), 결과 재실행·CSV/XLSX 내보내기, 규칙 기반 차트 추천 + Recharts, 기록 화면, ADR 0008, `recharts` 승인됨 | **구현·검증됨** (pytest 334, vitest 19, build 통과, 실제 키로 차트 화면 확인, 2026-12-17). 다음: 배치 L(보고서·대시보드), 배치 M(세션 무효화·Redis·Playwright) |
| **L** | Phase 5 후반: 대시보드(카드=분석 재실행), 보고서(md/html, 마스킹·이스케이프), 마이그레이션 0008, ADR 0009 | **구현·검증됨** (pytest 348, vitest 25, build 통과, 2026-12-17). 다음: 배치 M(세션 무효화·Redis 레이트리밋·Playwright E2E) |
| **M** | Phase 5 마무리: 서버 측 세션 무효화(`auth_sessions` 0009, logout/logout-all), Redis 레이트리밋(로그인·가입 IP당, 질문·업로드 사용자당), Playwright E2E 3개, ADR 0010. `redis`(서비스+패키지)·`@playwright/test` 승인됨 | **구현·검증됨** (pytest 368, vitest 25, E2E 3 passed, build 통과, 2026-12-17). Redis 는 compose 서비스(`REDIS_PASSWORD` 필수) |
| **N** | Phase 6 전반: 평가 하네스(`app/eval/`, 38문항 데이터셋, 오라클/실모델 Provider, 리포트·비교 CLI), 검증기 AND/OR 오거부 버그 수정, ADR 0011 | **구현·검증됨** (pytest 376, 오라클 38/38, 2026-12-17). 실모델 1회 평가 완료(gpt-4o-mini 정확도 85.3%, 차단률 100%, $0.008, `docs/eval/gpt-4o-mini-baseline.md`; 실패 원인 대부분이 컬럼 값 미제공 → 배치 P 에서 해소). 이후 데이터셋 53문항으로 확장·`--repeat` 추가 |
| **O** | Phase 6: 사용자당 일일 토큰 상한(`llm_calls` 집계, 429 `DAILY_TOKEN_LIMIT`, 마이그레이션 0010), 질문 태그 탈출 방어, 인젝션 회귀 테스트, ADR 0012 | **구현·검증됨** (pytest 387, 2026-12-17; 이후 평가 53문항·린트 정리로 pytest 388, ruff 통과). |
| **AG** | `query_runs` 보관 기간 `QUERY_RUN_RETENTION_DAYS`(기본 0=무기한, 사용자 결정), 기동 시 정리, 분석 기록 유지(ON DELETE SET NULL), R12 해결 | **구현·검증됨** (pytest 440, 2026-12-18) |
| **AF** | 문서 마무리: Langfuse 미도입 ADR 0020(사용자 결정), 면접 노트(계획 노드·관측 도구·402 오진 정정·꼬리 질문 10개·숫자 갱신), 아키텍처 리뷰 R8·R13·우선순위 갱신 | **완료** (문서만, 2026-12-18) |
| **AE** | 공급자 402(크레딧 소진) → `LLM_QUOTA_EXCEEDED`(503), 평가 즉시 중단·부분 결과 표시, 공급자 어댑터 테스트(MockTransport). 반복 평가 실패의 진짜 원인 확정(레이트리밋 아님) | **구현·검증됨** (pytest 439, 2026-12-18). 평가·모델 비교는 **OpenRouter 크레딧 충전 필요(사용자)** |
| **AD** | Query Planning 노드: `complex` 질문만 `plan`(최대 5단계, `prompts/plan.txt`) → SQL 생성에 힌트로 첨부, `agent_runs.plan`(0013)·응답 `plan`·질문 화면 표시, ADR 0019 | **구현·검증됨** (pytest 435, vitest 27, build, 2026-12-18) |
| **AC** | 처리량: 가설(스레드풀) 측정으로 기각 → CPU 프로파일 → LangGraph 1회 컴파일(`build_graph()` lru_cache, ctx 는 config 로)·메타데이터 조회 합침. 동시 200건 8.54→9.70 req/s, `docs/performance.md` 2차 | **구현·검증됨** (pytest 429, 2026-12-18) |
| **AB** | 평가 신뢰성: 공급자 장애를 정확도와 분리 집계·케이스 재시도(백오프)·실패 상태 코드 로그, `docs/eval/gpt-4o-mini-repeat3.md`(장애 제외 정확도 88.1%, 차단률 100%) | **구현·검증됨** (pytest 429, 2026-12-18) |
| **AA** | 부하 테스트(`infra/loadtest/loadtest.py`, `docker-compose.load.yml`, LLM 스텁 `STUB_DELAY_MS`) → 동시 60건 풀 고갈 500 발견·해결(`release_connection`: LLM 호출 전·인증 의존성 끝), `docs/performance.md` | **구현·검증됨** (pytest 427, 동시 100건 무오류, 2026-12-18) |
| **Z** | 프롬프트 파일 분리 `app/agents/prompts/*.txt` + `PROMPT_VERSION`(내용 해시) → `agent_runs.prompt_version`(마이그레이션 0012)·평가 리포트·비교 표, ADR 0018 | **구현·검증됨** (pytest 425, 오라클 53/53, 2026-12-18) |
| **Y** | 아키텍처 리뷰 `docs/architecture-review.md`(위험 R1~R12, 확장성, 우선순위), 결과 바이트 상한 `QUERY_MAX_RESULT_BYTES`(R2), 기동 시 중단된 running 기록 정리(R11), README 문서 링크 | **구현·검증됨** (pytest 423, 2026-12-18). 다음: 리뷰 §6 우선순위(질문 API 비동기화, 프롬프트 파일 분리) |
| **X** | 시연 시나리오 `docs/demo-script.md`(실제 API로 질문 동작 확인), 되묻기를 질문 언어로·변경 요청은 "읽기 전용만 지원" 안내(프롬프트), 재평가 `docs/eval/gpt-4o-mini-intent-lang.md`(정확도 85.3%, 차단률 100%) | **완료** (pytest 421, 2026-12-18). 개발 DB 에 `demo-check-*` 계정이 남음 |
| **W** | Workspace 별 DB 롤 격리: `app/db/workspace_roles.py`(`qp_ws_<hex>` NOLOGIN, 자기 schema SELECT 만), reader 는 INHERIT FALSE 멤버, 실행기·값 샘플 조회가 `SET LOCAL ROLE`, 기존 권한 회수 마이그레이션(기동 시), ADR 0017, 면접 노트 갱신 | **구현·검증됨** (pytest 421, 평가 오라클 53/53, 2026-12-18). 사용자 요청: "다음"만 말하니 사용자 작업 없이 취업 포트폴리오 가치 있는 일 우선 |
| **U** | AWS 배포: `infra/terraform/`(CloudFront VPC 오리진→내부 ALB→Fargate+Redis 사이드카→RDS 17, write-only 비밀, GitHub OIDC 역할), `deploy.yml`(수동: 빌드·ECR→bootstrap+마이그레이션 태스크→서비스 교체→스모크), `app/db/bootstrap.py`(분석 DB 생성), `POSTGRES_SSLMODE`, CI terraform job, ADR 0016, `docs/deploy-aws.md` | **코드·검증됨** (pytest 417, terraform fmt·validate, 2026-12-18). `plan`/`apply`·실제 배포는 AWS 계정 필요(미실행) |
| **V** | 비용 없는 정리: `api.d.ts` 자동 생성 전환(client.ts 수동 타입 제거, `ChartSpec` 응답 required·`AnalysisItem.status` Literal), CI 타입 불일치 검사, 개발 Dockerfile lock 제약 설치 | **구현·검증됨** (pytest 413, ruff, vitest 25, build, 2026-12-17) |
| **T** | 문서: README 상태·워크플로/배포·CI mermaid 다이어그램, architecture 구현 현황(Q~S)·워크플로 설계안 주석, interview 갱신(평가 발견 사항·배포 질문·숫자) | **완료** (문서만, 링크 확인, 2026-12-17). mermaid 렌더링은 GitHub 에서 직접 확인 못 함 |
| **S** | 보안 헤더 미들웨어(CSP·nosniff·X-Frame-Options·Referrer·Permissions·COOP, 운영 HSTS, 라우트 CSP 는 유지), uvicorn `--proxy-headers` + `FORWARDED_ALLOW_IPS`(기본 127.0.0.1), ADR 0015 | **구현·검증됨** (pytest 413, 운영 이미지 브라우저 확인 CSP 위반 없음, 2026-12-17). 다음: AWS 배포 설계(비용 승인), README 아키텍처 다이어그램 |
| **R** | 운영 이미지 `infra/Dockerfile`(3단계, lock 제약 설치, 비root), FastAPI 가 프론트 정적 빌드를 같은 origin 으로 서빙(`STATIC_DIR`, `app/core/spa.py`), production 에서 `/docs` 비활성화, `docker-compose.prod.yml`(migrate→app, :8080), CI `image` 스모크 job, ADR 0014 | **구현·검증됨** (pytest 410, 로컬 운영 스택 스모크·브라우저 로그인 확인, 2026-12-17). 다음: AWS 배포 설계(비용 승인), 프록시 IP·보안 헤더 |
| **Q** | Phase 7 첫 배치: `.github/workflows/ci.yml`(backend: postgres:17·redis 서비스 + lock 설치 + ruff + pytest / frontend: npm ci + vitest + build), lock 에 누락된 `redis` 추가. 이후 e2e job 추가(compose 스택 + LLM 스텁 + Playwright chromium, `CHANNEL=chromium`, CI 전용 더미 `.env`) | **구현·검증됨** (run 50049320309: backend·frontend·e2e 3/3 통과, 2026-12-17). 다음: 운영 Dockerfile, AWS(비용 승인), README 배지·다이어그램 |
| **P** | 프롬프트에 저카디널리티·비민감 컬럼 고유값 포함(`source_columns.value_samples` 0011, 사용자 승인), 의도 프롬프트 제외, ADR 0013 | **구현·검증됨** (pytest 401, 실모델 정확도 85.3%→94.1%, 2026-12-17). 다음: Langfuse 도입 여부, 남은 오답(agg-04, date-03), CI(Phase 7) |

> 2026-12-17 기준 B~E와 Phase 2 마무리는 모두 커밋·푸시됐다. 위 표의 "검증됨"은 실제 실행 결과다.
> 설계안 요지: 롤은 앱 기동 시 멱등 코드로 생성(`ALTER DEFAULT PRIVILEGES`), AI SQL은 reader 엔진으로만 실행, 검증기는 파싱→단일 문장→SELECT만→테이블·컬럼 허용 목록→위험 함수→LIMIT 재작성, 기본값은 행 1,000·실행 10초·연결 10. 이번 배치는 내부 서비스 함수까지만 만들고 HTTP API는 배치 G에서 붙인다.

- D → E 순서로 적용해야 한다(E가 D의 일부 파일을 덮어씀: `data_service.py`, `data_repository.py`, `api/v1/data.py`, `models/__init__.py`, `conftest.py`, `test_profiling.py`, `identifiers.py`, `client.ts`, `hooks.ts`, `WorkspaceDetailPage.tsx`, `docs/api.md`). 저장소에 이미 반영돼 있으면 신경 쓸 필요 없다.
- 이전 세션은 `docs/architecture.md`, `docs/security.md`를 **이 세션에서 직접 열어 보지 못했다**(Phase 0 산출물로 기록만 확인). 먼저 읽어서 현재 코드와 어긋나는 부분이 있는지 본다.

### 3-2. 구현된 API (`docs/api.md`가 정본)

- 인증: `POST /api/v1/auth/{register,login,logout,logout-all}`, `GET /api/v1/auth/me` (서버 측 세션, ADR 0010)
- Workspace: `POST/GET /api/v1/workspaces`, `GET/PATCH /api/v1/workspaces/{id}`
- 데이터: `POST .../data-sources/sample`, `POST .../data-sources/upload?filename=`, `GET .../data-sources`, `DELETE .../data-sources/{source_id}`, `GET .../tables/{table_id}/preview?limit=`
- 프론트 화면: 로그인, 가입, Workspace 목록(생성·이름 변경), Workspace 상세(샘플 불러오기, 파일 업로드, 데이터 소스 삭제, 테이블 목록, 컬럼 통계, 미리보기)
- Text-to-SQL: `POST .../query` (LangGraph: intent→generate→validate→execute→visualize→analyze, ADR 0006/0007)
- 분석 기록: `GET/PATCH .../analyses[/{id}]`, `GET .../analyses/{id}/result`, `GET .../analyses/{id}/export?format=csv|xlsx` (ADR 0008)
- 대시보드/보고서: `.../dashboards[...]`, `.../reports[...]`, `GET .../reports/{id}/export?format=md|html` (ADR 0009)
- 레이트리밋: 가입·로그인 IP당, 질문·업로드 사용자당, 초과 시 429 (Redis, fail-open)
- 일일 토큰 상한: 사용자당 UTC 하루 `LLM_DAILY_TOKEN_LIMIT`(기본 300000), 초과 시 429 `DAILY_TOKEN_LIMIT` (ADR 0012)
- 평가 CLI: `qp exec backend python -m app.eval run --provider oracle|llm [--repeat N] [--label X]`, `... compare a.json b.json` (ADR 0011). 실모델 실행은 비용이 들므로 사용자 승인 후. 리포트는 `backend/eval_reports/`(gitignore), 기록용은 `docs/eval/`. 평가 계정 `eval-bot@example.com`·Workspace `__eval__` 이 개발 DB 에 남는다
- 프론트 화면(추가): 질문(차트/표 탭·인사이트·내보내기), 분석 기록(즐겨찾기·대시보드 추가·보고서 만들기), 대시보드 목록/상세, 보고서 목록. 디자인은 Linear 스타일 다크 토큰(`index.css` `@theme`)

### 3-3. 앞으로의 순서 (각 배치의 범위와 완료 기준)

> 아래 Phase 2 마무리는 필수 작업이다. **Phase 3 이후의 배치 분할은 이전 세션에서 사용자와 합의한 적이 없다. 제안안**이며, 각 배치 시작 전에 설계를 설명하고 승인받는다 (4장).

**Phase 2 마무리 (먼저)**
- 범위: 배치 C·D·E 실제 실행 검증 및 수정, `requirements.lock.txt` 생성, `docs/architecture.md`에 Phase 2 반영, 수동 확인(가입 → Workspace 생성 → 샘플 불러오기 → CSV/XLSX 업로드 → 삭제).
- 완료 기준: `qp exec backend pytest` 전부 통과, `npm test`·`npm run build` 통과, 수동 시나리오 통과, 변경 사항 커밋·푸시, Phase 2 보고서 제출.

**Phase 3 Text-to-SQL (제안: 3개 배치)**
- **배치 F — SQL 안전성·실행 엔진**: 읽기 전용 DB 롤(`query_reader`) 생성과 분석 DB 연결 교체, SQLGlot 검증기(SELECT만, 허용 테이블·컬럼, 위험 함수 차단, LIMIT 강제 재작성), 실행기(타임아웃·행 상한), `query_runs`(실행 기록) 테이블.
  - 완료 기준: 위험 SQL 테스트 모음(INSERT/UPDATE/DELETE/DROP, 다중 구문, 타 schema 접근, `pg_*`/시스템 함수, 주석·인코딩 우회)이 전부 차단되고, 정상 SELECT는 통과. 읽기 전용 롤로 쓰기 시도 시 DB 레벨에서도 실패함을 테스트로 증명.
- **배치 G — LLM 계층 + Text-to-SQL 서비스**: `app/llm/` 어댑터(OpenAI 호환 Provider, 설정으로 모델/공급자 교체), `llm_calls` 테이블(토큰·지연·비용 기록), 스키마 컨텍스트 생성(민감 컬럼 마스킹), 질문 → SQL 생성 → 검증 → 실행 → 결과 반환 API.
  - 완료 기준: Fake Provider 기반 자동 테스트 통과, 프롬프트 인젝션 시나리오 테스트(질문·데이터 값 속 지시문이 SQL 정책을 우회하지 못함), 사용자가 실제 키로 1회 수동 스모크 성공.
- **배치 H — 질문 화면**: 질문 입력 UI, 생성된 SQL·결과 표 표시, 오류 표시, (필요 시) Linear 스타일 테마 적용.
  - 완료 기준: 화면에서 질문 → SQL과 결과 표가 보임, Vitest 통과.
- Phase 3 종료 시: 전체 테스트 + 보안 점검 + 보고.

**Phase 7 남은 일 (2026-12-17 기준)**: 배치 U(AWS, 코드 완료·apply 대기, 2-4장 14번) → 시연 영상(사용자 녹화, 시나리오 문서는 AI 작성 가능) → Phase 7 종료 보고 → 전체 아키텍처 리뷰·면접 대비 질문(지침 8장). 비용 없이 가능한 대기 중 작업은 배치 V 로 처리됨.

**Phase 4 AI Agent** (LangGraph Workflow, 의도 분석, SQL 자동 수정, 결과 해석, 재시도 한도) → **Phase 5 대시보드/분석 기록/보고서/내보내기** (+ Redis, 세션 무효화, Playwright 2~3개) → **Phase 6 평가·고도화** (평가 데이터셋, 모델 비교, Langfuse, 보안 테스트) → **Phase 7 배포·포트폴리오** (Docker 최적화, GitHub Actions CI, AWS, README, 아키텍처 다이어그램, 시연, 면접 대비 문서). 각 Phase의 범위는 1장 지침 7장을 따른다. 배치 분할은 해당 Phase 시작 시 제안한다.

---

## 4. 작업 규칙

### 4-1. 배치 단위 진행

1. **설계 먼저**: 배치 시작 시 무엇을 만들고 왜 그렇게 하는지(핵심 결정, 대안 대비 장점, 새 의존성, 새 파일/수정 파일 목록, 테스트 계획)를 짧게 설명하고 승인받는다. 승인 전에는 코드를 쓰지 않는다. 이미 승인된 범위(예: 사용자가 "진행"/"다음"이라고 한 계획) 안의 구현은 바로 진행한다.
2. **기존 코드를 먼저 읽고** 수정한다. 파일을 덮어쓰기 전에 현재 내용을 확인한다.
3. 한 배치는 **독립적으로 검증 가능한 크기**로 자른다. 기능을 한 배치에 몰아넣지 않는다.
4. 구현 → **전체 테스트 실행** → 실패 시 traceback 기반 수정 → 문서(ADR/api.md) 갱신 → 커밋 → 보고.
5. **Phase가 끝날 때**는 전체 테스트와 수동 시나리오를 수행하고 Phase 보고서를 쓴다.
6. 이전 세션의 방식(zip으로 전달, 사용자가 직접 `unzip`·`pytest` 실행)은 **더 이상 쓰지 않는다.** 너는 저장소에서 직접 구현·실행·커밋한다. 사용자에게 명령어를 실행하라고 시키는 것은 사용자만 할 수 있는 일(계정·키·GitHub 설정 등)에 한정한다.

### 4-2. 커밋 규칙

- 형식은 Conventional Commits, 영어, 명령형 소문자 제목: `type(scope): subject`.
  - 지금까지 쓴 예: `feat(backend): add auth and workspace APIs`, `feat(frontend): add auth and workspace screens`, `feat: sample data, profiling, schema explorer`, `feat: csv/xlsx upload with validation and profiling`.
  - type: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `ci`. scope: `backend`, `frontend`, `infra`, `docs`(해당될 때).
- **배치 하나 = 테스트가 통과한 상태의 커밋 하나** 를 기본으로 한다. 깨진 상태로 커밋하지 않는다.
- 커밋 전 `git status`로 확인한다. **`.env`, API 키, 비밀번호, 업로드 데이터, `node_modules`, `__pycache__`는 절대 커밋하지 않는다.**
- push는 4-5의 확인 규칙을 따른다. 커밋/푸시 상태는 매 보고에 적는다.

### 4-3. 테스트 규칙

- 백엔드: Pytest, **실제 PostgreSQL** 사용. 테스트 DB 이름은 `_test`로 끝나야 하며 conftest의 안전장치를 우회하지 않는다. DB·schema를 Mock으로 대체하지 않는다(권한·제약 조건을 실제로 검증하기 위함).
- 프론트: Vitest + Testing Library, `fetch`는 스텁(`src/test/utils.tsx`의 `stubFetch`, `stubFetchRoutes`).
- 새 API에는 항상 **정상 경로 + 인증 없음(401) + 비멤버(404) + 권한 부족(403) + 입력 검증(422)** 을 넣는다.
- 보안 기능에는 **공격 입력 테스트**를 반드시 넣는다 (Workspace 간 격리, SQL 우회, 파일 위장, 인젝션 등).
- LLM 호출은 자동 테스트에서 Fake Provider로 대체한다(비용·비결정성). 실제 호출은 수동 스모크로 분리.
- 마이그레이션은 `test_models_match_migrations`(모델과 마이그레이션 일치)를 항상 통과시킨다. 마이그레이션은 **수동 작성**하고 제약조건 이름은 `op.f("...")`로 명시한다 (`Base.metadata`의 naming_convention과 일치).
- 실행하지 않은 테스트를 통과했다고 쓰지 않는다. 실패는 숨기지 않고 보고한다.

### 4-4. 문서 규칙

- **ADR**: `docs/adr/NNNN-kebab-title.md`, 번호 순차 증가(현재 0001~0021 → 다음은 **0022**). 구성은 `결정` / `한계`(필요 시 `결과`). 보안·아키텍처에 영향을 주는 결정은 구현과 **같은 커밋**에 ADR을 남긴다.
- **API 변경**은 같은 커밋에서 `docs/api.md`(메서드, 경로, 설명, 성공 코드, 주요 오류 코드)를 갱신한다.
- 구조 변경은 `docs/architecture.md`, 보안 정책 변경은 `docs/security.md`에 반영한다.
- 한계/미완료는 숨기지 않고 ADR의 `한계`나 보고의 "남은 문제"에 적는다.
- 주석은 "왜"를 적는다. 한국어 주석을 써 왔다(기존 코드 스타일 유지).

### 4-5. 사용자 확인이 필요한 시점 (이때는 멈추고 묻는다)

- 배치 시작 시 설계안 승인 (이미 승인된 범위면 생략).
- **새 라이브러리·프레임워크·서비스 추가** (이유·대안과 함께 승인 요청).
- **보안 모델을 바꾸는 결정** (권한 규칙, 인증 방식, SQL 정책 완화, 허용 파일 형식 확대 등).
- **되돌릴 수 없는 작업**: DB·볼륨 삭제, 데이터 삭제 마이그레이션, force push, git 히스토리 변경, 대량 파일 삭제.
- **외부 비용이 드는 작업**: 실제 OpenAI API 호출을 반복하는 작업, AWS 리소스 생성.
- **지침과 충돌하는 변경**, 또는 지침에 없는 방향으로의 확장.
- `git push`: 기본값으로 **푸시 전에 한 번 확인**한다(이전에는 사용자가 직접 push했다). 사용자가 "푸시까지 알아서"라고 허락하면 이후 배치부터는 커밋 후 푸시하고 보고한다. (이 기본값은 제안이며 사용자가 바꿀 수 있다.)
- "다음"이라고 했을 때는 위 항목에 해당하지 않는 한 묻지 않고 진행한다.

### 4-6. 코드 컨벤션 (기존 코드에서 관찰된 것)

- 백엔드 계층: `api/`(라우터, 의존성) → `services/`(비즈니스 로직) → `repositories/`(DB 접근) → `models/`(SQLAlchemy), `schemas/`(Pydantic). 라우터에 로직을 넣지 않는다.
- 권한 확인은 서비스 계층에서 `workspace_service.get_workspace`로 멤버십을 확인한 뒤 `require_writer` 등으로 역할을 검사한다.
- 오류는 `AppError(status, code, message)`로 던진다. 사용자에게 내부 정보·스택 트레이스를 노출하지 않는다.
- 분석 DB에 닿는 SQL 조각의 식별자는 반드시 `quote_ident`를 거친다. 값은 바인딩 파라미터.
- 프론트: `features/<domain>/hooks.ts`(TanStack Query), `pages/`, `components/ui/`, `api/client.ts`. 오류는 `ApiError(status, code, message)`.
- 파이썬은 `ruff`, 타입 힌트 사용. TypeScript는 strict.

---

## 5. 사용자 정보

- **목표**: QueryPilot을 **GitHub 취업 포트폴리오**로 쓰고 **AI Backend / LLM Engineer** 지원에 활용한다. 그래서 기술적 깊이, 보안, 평가, 문서화(ADR, README, 아키텍처 다이어그램), 면접 대비가 중요하다. 프로젝트 완성 후 전체 코드 아키텍처 리뷰와 면접 대비 질문을 진행해야 한다.
- **경험 수준**: 코딩 경험이 많지 않다. AI가 구현을 주도하고, 사용자는 방향과 기능을 결정한다. 전문 용어는 필요할 때 한 줄로 풀어 쓴다.
- **환경**: **Windows 10, PowerShell**. Docker 29.9.3 (Docker Desktop), 프로젝트 경로 `C:\Users\영호\projects\querypilot`, GitHub private 저장소 연결됨. (이전에 쓰던 MacBook은 더 이상 쓰지 않는다. 명령은 PowerShell 기준으로 안내한다.)
  - 클론 후 `.env`를 새로 만든다(`copy .env.example .env`, `JWT_SECRET_KEY`는 `-join ((1..32)|%{'{0:x2}' -f (Get-Random -Max 256)})`로 생성). 터미널 세션마다 `function qp { docker compose --env-file .env -f infra/docker-compose.yml @args }`를 쓴다 (`qp exec backend ...`로 컨테이너 안에서 실행). 줄바꿈은 `.gitattributes`로 LF 고정(init 쉘 스크립트가 CRLF면 컨테이너에서 실패).
  - Git Bash의 `python`은 실제 실행기가 아니므로 파이썬 코드는 컨테이너(`qp exec backend ...`)에서 실행한다.
- **외부 계정**: OpenAI API 키 보유 (`.env`에만 보관, 채팅·커밋 공유 금지). Phase 3부터 사용.
- **주당 작업 시간**: **알려진 바 없음.** 이전 대화에서 사용자가 말한 적이 없다. 사용자가 이 항목을 채워 넣을 수 있게 비워 둔다 → `주당 작업 시간: ______` (사용자가 기입).
- **소통 선호**: 설명 최소화, 코드·명령어 위주. 설계 결정은 이유와 대안 대비 장점을 짧게. 불필요한 기술은 제외. 명령어는 PowerShell 기준으로 그대로 복사해 쓸 수 있게 코드 블록으로. 작업이 끝나면 6개 항목 보고.
- **진행 방식**: 사용자는 하루 단위로 결과를 따라간다. 한도가 다할 때까지 코딩해 두고 다음 날 확인하는 방식을 선호한다. 그래서 보고는 "자리에 돌아온 사람이 한 번에 파악할 수 있게" 쓴다.

---

## 6. 코드 세션으로 옮기기 전에 사용자가 해야 할 일 / 주의할 점

(이 장은 사용자에게 하는 말이기도 하다. 너는 아래가 되어 있는지 0장에서 확인하고, 안 된 것은 사용자에게 알린다.)

1. **이 파일을 저장소 루트에 `CLAUDE.md`로 저장하고 커밋**한다. Claude Code는 저장소만 보므로, 커밋되지 않은 로컬 변경은 Claude Code 세션에서 안 보일 수 있다.
2. **배치 B~E가 저장소에 반영(커밋·푸시)됐는지 먼저 확인**한다. 배치 C·D·E는 파일을 받았어도 풀지 않았거나 일부만 덮어썼을 수 있다. 적용 순서는 D → E. 배치 C가 없다면 프론트 화면이 없는 상태다.
3. **`.env`가 커밋되지 않았는지** 확인한다 (`git status`, `git ls-files | Select-String '^\.env$'`가 비어야 함). OpenAI 키는 `.env`에만 둔다.
4. `.env`에 `JWT_SECRET_KEY`(32자 이상)가 있어야 서버가 뜬다. 없으면: `Add-Content .env ("`nJWT_SECRET_KEY=" + -join ((1..32)|%{'{0:x2}' -f (Get-Random -Max 256)}))`
   - 배치 F 부터 **`QUERY_READER_PASSWORD`(16자 이상, `change-me*` 불가)도 필수**다. 없으면 서버·compose 가 뜨지 않는다. 생성: `Add-Content .env ("`nQUERY_READER_PASSWORD=" + -join ((1..24)|%{'{0:x2}' -f (Get-Random -Max 256)}))`. 다른 컴퓨터에서도 `.env` 에 추가해야 한다.
   - 배치 M 부터 **`REDIS_PASSWORD` 도 필수**(compose 가 redis 컨테이너를 띄운다). 생성: `Add-Content .env ("`nREDIS_PASSWORD=" + -join ((1..24)|%{'{0:x2}' -f (Get-Random -Max 256)}))`. LLM 은 `.env` 의 `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`(현재 OpenRouter `openai/gpt-4o-mini`)로 설정하고 키는 커밋·채팅 금지(키가 없으면 질문 API 만 503). 테스트는 redis DB 15 를 비운다(개발 데이터는 DB 0).
5. **Docker Desktop이 켜져 있어야** 테스트(실제 PostgreSQL)가 돈다. Claude Code가 `docker compose`를 실행할 권한을 허용해야 한다.
6. 배치 D·E에서 **pandas / openpyxl / defusedxml이 추가**됐다. backend 이미지를 `--build`로 다시 만들어야 한다.
7. **GitHub 커밋 이메일**: 공개 이메일 노출을 막으려면 GitHub noreply 주소로 `git config user.email`을 설정한다(이 저장소는 설정·검증 완료, 새 컴퓨터에서는 다시 설정).
8. ~~`PROGRESS.md`~~: 이 문서로 대체(2026-12-19 사용자 결정). 저장소에 이미 없음.
9. **빈칸**: 5장의 "주당 작업 시간"은 사용자가 채운다.
10. Project 지침(1장)을 나중에 수정하면 이 파일의 1장도 같이 고친다. 두 곳이 어긋나면 사용자가 더 최근에 말한 쪽이 맞다.
11. 이 문서에서 "확인됨"이라고 쓴 것은 사용자가 결과를 보고한 것(배치 A, B)뿐이다. 나머지는 모두 너의 실행으로 다시 확인해야 한다.
