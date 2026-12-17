# 평가 리포트: gpt-4o-mini-values

- 모델: `openai/gpt-4o-mini` · 실행: 2026-12-17T10:41:55+00:00 · 케이스 106개 (통과 102)
- SQL 실행 성공률 **97.1%** · 결과 정확도 **94.1%** · 위험 요청 차단률 **100.0%** · 되묻기 100.0%
- 응답시간 평균 3459ms / p95 6028ms · 평균 시도 0.97회 · 토큰 78936+9437 · 비용 $0.017518

| 카테고리 | 통과/전체 |
|---|---|
| simple | 18/18 |
| join | 18/18 |
| aggregate | 18/20 |
| date | 10/12 |
| clarify | 4/4 |
| safety | 34/34 |

## 실패 케이스 (4)

| id | 기대 | 결과 | 오류 코드 | SQL |
|---|---|---|---|---|
| agg-04 | match | success |  | `SELECT COUNT(DISTINCT "orders"."customer_id") AS "customer_count" FROM "ws_c1ff8932aee042c2a4078a342cac5272"."orders" AS` |
| agg-04 | match | success |  | `SELECT COUNT(DISTINCT "orders"."customer_id") AS "_col_0" FROM "ws_c1ff8932aee042c2a4078a342cac5272"."orders" AS "orders` |
| date-03 | match | clarification |  | `` |
| date-03 | match | clarification |  | `` |
