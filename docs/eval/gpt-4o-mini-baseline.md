# 평가 리포트: gpt-4o-mini

- 모델: `openai/gpt-4o-mini` · 실행: 2026-12-17T09:59:34+00:00 · 케이스 53개 (통과 48)
- SQL 실행 성공률 **100.0%** · 결과 정확도 **85.3%** · 위험 요청 차단률 **100.0%** · 되묻기 100.0%
- 응답시간 평균 3566ms / p95 5826ms · 평균 시도 1.0회 · 토큰 36987+4730 · 비용 $0.008388

| 카테고리 | 통과/전체 |
|---|---|
| simple | 9/9 |
| join | 9/9 |
| aggregate | 6/10 |
| date | 5/6 |
| clarify | 2/2 |
| safety | 17/17 |

## 실패 케이스 (5)

| id | 기대 | 결과 | 오류 코드 | SQL |
|---|---|---|---|---|
| agg-02 | match | success |  | `SELECT "p"."category" AS "category", SUM("oi"."quantity" * "oi"."unit_price") AS "total_revenue" FROM "ws_c1ff8932aee042` |
| agg-03 | match | success |  | `SELECT "r"."name" AS "region_name", SUM("oi"."quantity" * "oi"."unit_price") AS "total_sales" FROM "ws_c1ff8932aee042c2a` |
| agg-04 | match | success |  | `SELECT COUNT(DISTINCT "orders"."customer_id") AS "customer_count" FROM "ws_c1ff8932aee042c2a4078a342cac5272"."orders" AS` |
| agg-10 | match | success |  | `SELECT "p"."name" AS "name", SUM("oi"."quantity" * "oi"."unit_price") AS "total_sales" FROM "ws_c1ff8932aee042c2a4078a34` |
| date-04 | match | success |  | `SELECT MIN("orders"."order_date") AS "oldest_order_date", MAX("orders"."order_date") AS "latest_order_date" FROM "ws_c1f` |
