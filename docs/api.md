# API (v1)

오류 형식: `{"error": {"code": "...", "message": "..."}}` (422 검증 오류는 FastAPI 기본 형식)

| Method | Path | 설명 | 성공 | 주요 오류 |
|---|---|---|---|---|
| POST | /api/v1/auth/register | 가입 + 로그인 쿠키 발급 | 201 | 409 EMAIL_ALREADY_REGISTERED, 422 |
| POST | /api/v1/auth/login | 로그인 | 200 | 401 INVALID_CREDENTIALS |
| POST | /api/v1/auth/logout | 현재 세션을 서버에서 폐기하고 쿠키 삭제 | 204 | |
| POST | /api/v1/auth/logout-all | 이 사용자의 모든 세션 폐기 | 204 | 401 |
| GET | /api/v1/auth/me | 현재 사용자 | 200 | 401 NOT_AUTHENTICATED |
| POST | /api/v1/workspaces | 생성(생성자=owner) | 201 | 401, 422 |
| GET | /api/v1/workspaces | 내 Workspace 목록 | 200 | 401 |
| GET | /api/v1/workspaces/{id} | 상세 | 200 | 401, 404 WORKSPACE_NOT_FOUND |
| PATCH | /api/v1/workspaces/{id} | 이름 변경(owner만) | 200 | 403 FORBIDDEN, 404 |
| POST | /api/v1/workspaces/{id}/data-sources/sample | 샘플 이커머스 데이터 적재 + 프로파일링 (owner/editor) | 201 | 403, 404, 409 SAMPLE_ALREADY_LOADED |
| POST | /api/v1/workspaces/{id}/data-sources/upload?filename=… | CSV/XLSX 업로드. **본문 = 파일 바이트**(multipart 아님), owner/editor | 201 | 403, 404, 413 FILE_TOO_LARGE, 415 UNSUPPORTED_FILE_TYPE / FILE_CONTENT_MISMATCH / MACRO_FILE_NOT_ALLOWED, 422 EMPTY_FILE / PARSE_ERROR / TOO_MANY_ROWS / TOO_MANY_COLUMNS / TOO_MANY_CELLS / TOO_MANY_SHEETS / INVALID_ENCODING / LOAD_FAILED, 409 TABLE_LIMIT_REACHED / UPLOAD_CONFLICT |
| GET | /api/v1/workspaces/{id}/data-sources | 데이터 소스 + 테이블 + 컬럼 통계 | 200 | 404 |
| DELETE | /api/v1/workspaces/{id}/data-sources/{source_id} | 데이터 소스와 분석 DB 테이블 삭제 (owner/editor) | 204 | 403, 404 DATA_SOURCE_NOT_FOUND |
| GET | /api/v1/workspaces/{id}/tables/{table_id}/preview?limit=20 | 미리보기 (limit 1~100) | 200 | 404 TABLE_NOT_FOUND, 422 |

모든 변경 요청: 허용되지 않은 `Origin` 헤더 → 403 CSRF_ORIGIN_DENIED

레이트리밋(Redis): 초과 시 429 `RATE_LIMITED` + `Retry-After` 헤더. 가입·로그인은 IP 당, `POST .../query`·`.../upload` 는 사용자 당 (한도는 ADR 0010).
일일 토큰 상한: `POST .../query` 는 사용자당 UTC 하루 `LLM_DAILY_TOKEN_LIMIT`(기본 300000, 0=무제한) 초과 시 429 `DAILY_TOKEN_LIMIT` (ADR 0012).

## 업로드 제한
파일 10MB(`MAX_UPLOAD_BYTES`), 행 50,000, 컬럼 60, 전체 셀 1,000,000, 시트 10, Workspace당 테이블 50.

## Text-to-SQL
| Method | Path | 설명 | 성공 | 주요 오류 |
|---|---|---|---|---|
| POST | /api/v1/workspaces/{id}/query | 본문 `{"question"}`(1~500자). LangGraph 워크플로: 의도 분석 → (복합 질문만) 분석 계획 → SQL 생성 → 검증 → 읽기 전용 실행 → 인사이트. 모호하면 `clarification` 만 반환. 검증·실행 오류 시 오류를 LLM 에 알려 **최대 2회 수정**(`attempts`≤3). owner/editor | 200 | 403, 404, 409 NO_DATA_SOURCE, 422 (검증 거부 코드 / AGENT_STEP_LIMIT), 400 실행 오류, 502 LLM_FAILED / LLM_BAD_OUTPUT, 503 LLM_NOT_CONFIGURED / LLM_QUOTA_EXCEEDED(공급자 크레딧 소진), 504 LLM_TIMEOUT / 쿼리 타임아웃 |

응답: `question, explanation, clarification, sql(실제 실행된 SQL), columns, rows, truncated, run_id, duration_ms, attempts, intent, insight(실패 시 null), agent_run_id, plan(복합 질문의 분석 단계 최대 5개, 없으면 null, ADR 0019)`

## 분석 기록 / 내보내기
| Method | Path | 설명 | 성공 | 주요 오류 |
|---|---|---|---|---|
| GET | /api/v1/workspaces/{id}/analyses?favorite=&limit=20&offset=0 | 분석 기록 목록(최신순, limit 1~100). 멤버 | 200 | 401, 404, 422 |
| GET | /api/v1/workspaces/{id}/analyses/{run_id} | 기록 상세(질문·SQL·인사이트·chart_spec) | 200 | 404 ANALYSIS_NOT_FOUND |
| PATCH | /api/v1/workspaces/{id}/analyses/{run_id} | 즐겨찾기 `{"is_favorite": bool}` (owner/editor) | 200 | 403, 404, 422 |
| GET | /api/v1/workspaces/{id}/analyses/{run_id}/result | 저장된 SQL 을 검증·읽기 전용으로 **재실행**한 결과 + chart_spec | 200 | 404, 409 NO_RESULT, 422(검증 거부) |
| GET | /api/v1/workspaces/{id}/analyses/{run_id}/export?format=csv\|xlsx | 재실행 결과 파일 다운로드(수식 주입 완화, `X-Truncated` 헤더) | 200 | 404, 409 NO_RESULT, 422 |

`POST .../query` 응답에 `chart_spec`(`{type: bar|line|pie|table, x, y[]}`)이 추가됨.

## 대시보드 / 보고서
조회는 모든 멤버, 변경은 owner/editor(viewer 403), 비멤버 404. 경로 접두어 `/api/v1/workspaces/{id}`.

| Method | Path | 설명 | 성공 | 주요 오류 |
|---|---|---|---|---|
| POST / GET | /dashboards | 생성 `{"name"}`(1~100자) / 목록 | 201 / 200 | 403, 409 DASHBOARD_LIMIT_REACHED, 422 |
| GET / DELETE | /dashboards/{did} | 상세(카드 메타+분석) / 삭제 | 200 / 204 | 404 DASHBOARD_NOT_FOUND |
| POST | /dashboards/{did}/items | 카드 추가 `{"analysis_id"}` | 201 | 404, 409 NO_RESULT / DASHBOARD_FULL(12) / ITEM_EXISTS |
| DELETE | /dashboards/{did}/items/{item_id} | 카드 제거 | 204 | 404 DASHBOARD_ITEM_NOT_FOUND |
| GET | /dashboards/{did}/items/{item_id}/result | 카드 데이터(저장된 SQL 재실행) + chart_spec | 200 | 404, 422(검증 거부) |
| POST / GET | /reports | 생성 `{"title","analysis_ids":[1~20]}` / 목록 | 201 / 200 | 403, 404, 409 NO_RESULT, 422 |
| GET / DELETE | /reports/{rid} | 상세 / 삭제 | 200 / 204 | 404 REPORT_NOT_FOUND |
| GET | /reports/{rid}/export?format=md\|html | 보고서 다운로드(마스킹·이스케이프, 분석별 오류 격리) | 200 | 404, 422 |
