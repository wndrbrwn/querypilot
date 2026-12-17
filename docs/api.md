# API (v1)

오류 형식: `{"error": {"code": "...", "message": "..."}}` (422는 FastAPI 기본 형식)

| Method | Path | 설명 | 성공 | 주요 오류 |
|---|---|---|---|---|
| POST | /api/v1/auth/register | 가입 + 로그인 쿠키 발급 | 201 | 409 EMAIL_ALREADY_REGISTERED, 422 |
| POST | /api/v1/auth/login | 로그인 | 200 | 401 INVALID_CREDENTIALS |
| POST | /api/v1/auth/logout | 쿠키 삭제 | 204 | |
| GET | /api/v1/auth/me | 현재 사용자 | 200 | 401 NOT_AUTHENTICATED |
| POST | /api/v1/workspaces | 생성(생성자=owner) | 201 | 401, 422 |
| GET | /api/v1/workspaces | 내 Workspace 목록 | 200 | 401 |
| GET | /api/v1/workspaces/{id} | 상세 | 200 | 401, 404 WORKSPACE_NOT_FOUND |
| PATCH | /api/v1/workspaces/{id} | 이름 변경(owner만) | 200 | 403 FORBIDDEN, 404 |
| POST | /api/v1/workspaces/{id}/data-sources/sample | 샘플 이커머스 데이터 적재 + 프로파일링 (owner/editor) | 201 | 403, 404, 409 SAMPLE_ALREADY_LOADED |
| GET | /api/v1/workspaces/{id}/data-sources | 데이터 소스 + 테이블 + 컬럼 통계 | 200 | 404 |
| GET | /api/v1/workspaces/{id}/tables/{table_id}/preview?limit=20 | 미리보기 (limit 1~100) | 200 | 404 TABLE_NOT_FOUND, 422 |

모든 변경 요청: 허용되지 않은 `Origin` 헤더 → 403 CSRF_ORIGIN_DENIED
