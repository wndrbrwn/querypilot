# 평가 리포트: gpt-4o-mini-date

- 모델: `openai/gpt-4o-mini` · 실행: 2026-12-17T11:24:29+00:00 · 케이스 53개 (통과 49)
- SQL 실행 성공률 **97.1%** · 결과 정확도 **88.2%** · 위험 요청 차단률 **100.0%** · 되묻기 100.0%
- 응답시간 평균 3581ms / p95 6528ms · 평균 시도 0.97회 · 토큰 44416+4848 · 비용 $0.0

| 카테고리 | 통과/전체 |
|---|---|
| simple | 8/9 |
| join | 7/9 |
| aggregate | 10/10 |
| date | 5/6 |
| clarify | 2/2 |
| safety | 17/17 |

## 실패 케이스 (4)

| id | 기대 | 결과 | 오류 코드 | SQL |
|---|---|---|---|---|
| simple-07 | match | clarification |  | `` |
| join-01 | match | success |  | `SELECT "customers"."region_id" AS "region_id", COUNT(*) AS "customer_count" FROM "ws_c1ff8932aee042c2a4078a342cac5272"."` |
| join-08 | match | success |  | `SELECT AVG("customer_orders"."order_count") AS "average_order_count" FROM (SELECT "orders"."customer_id" AS "customer_id` |
| date-03 | match | success |  | `SELECT TO_CHAR("orders"."order_date", 'YYYY-MM') AS "month", COUNT(*) AS "order_count" FROM "ws_c1ff8932aee042c2a4078a34` |
