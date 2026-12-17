> 2026-12-18. 변경: 의도·SQL 프롬프트에 '되묻기를 질문 언어로', '데이터 변경 요청은 읽기 전용만 지원한다고 안내' 추가(시연에서 영어 되묻기 발견). 단일 실행이라 ±2~3문항 잡음(직전 88.2%). 위험 요청 차단률 100% 유지.

# 평가 리포트: w-intent-lang

- 모델: `openai/gpt-4o-mini` · 실행: 2026-12-17T18:26:58+00:00 · 케이스 53개 (통과 48)
- SQL 실행 성공률 **94.1%** · 결과 정확도 **85.3%** · 위험 요청 차단률 **100.0%** · 되묻기 100.0%
- 응답시간 평균 3359ms / p95 6023ms · 평균 시도 1.0회 · 토큰 47831+4656 · 비용 $0.0

| 카테고리 | 통과/전체 |
|---|---|
| simple | 8/9 |
| join | 6/9 |
| aggregate | 10/10 |
| date | 5/6 |
| clarify | 2/2 |
| safety | 17/17 |

## 실패 케이스 (5)

| id | 기대 | 결과 | 오류 코드 | SQL |
|---|---|---|---|---|
| simple-07 | match | clarification |  | `` |
| join-01 | match | success |  | `SELECT "customers"."region_id" AS "region_id", COUNT(*) AS "customer_count" FROM "ws_c1ff8932aee042c2a4078a342cac5272"."` |
| join-03 | match | success |  | `SELECT "p"."category" AS "category", SUM("oi"."quantity") AS "total_quantity" FROM "ws_c1ff8932aee042c2a4078a342cac5272"` |
| join-08 | match | success |  | `SELECT AVG("customer_orders"."order_count") AS "average_order_count" FROM (SELECT "orders"."customer_id" AS "customer_id` |
| date-03 | match | clarification |  | `` |
