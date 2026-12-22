# ADR 0008: 분석 기록 · 내보내기 · 차트

## 결정
- **기록은 `agent_runs` 확장**(마이그레이션 0007: `query_run_id, sql, row_count, insight, chart_spec, is_favorite`). 새 테이블 없음. `llm_calls.agent_run_id` 추가로 호출 ↔ 분석 연결 한계(ADR 0006/0007)를 해소.
- **결과 데이터는 저장하지 않는다.** 상세·내보내기는 저장된 SQL 을 `query_service.run_sql`(검증 → `query_reader` 롤)로 **다시 실행**한다. 장점: 민감 데이터가 앱 DB 에 복제되지 않고 항상 최신 권한·스키마를 따름(데이터 소스를 지운 뒤에는 422 로 거부됨). 단점: 결과가 시점에 따라 달라지고 재실행 비용이 든다. 재실행도 `query_runs` 감사 기록에 남는다.
- **권한**: 목록·상세·결과·내보내기는 모든 멤버(viewer 포함, 이미 미리보기 권한이 있음), 즐겨찾기 변경은 owner/editor. 다른 Workspace 의 기록 id 는 404(존재 은닉).
- **내보내기**: `GET .../analyses/{id}/export?format=csv|xlsx`. 행 상한은 `QUERY_MAX_ROWS`(잘리면 `X-Truncated: true`). CSV 는 UTF-8 BOM(엑셀 한글). **수식 주입 완화**: 업로드와 같은 `neutralize_formula` 를 헤더·셀에 적용(openpyxl 이 `=` 로 시작하는 문자열을 수식으로 저장하므로 필수). 파일명은 서버가 정한 `analysis-<id 앞 8자>.<ext>` (사용자 입력 미사용). `Cache-Control: no-store`.
- **차트 추천은 LLM 없는 규칙 기반**(`chart_builder`): 날짜 x → line(≤200점), 텍스트 x → 슬라이스 ≤8·단일 y·음수 없음이면 pie(단, 결과가 LIMIT 만큼 꽉 차 상위 N 같은 일부일 수 있으면 bar), ≤50개 범주면 bar, 그 외 표. y 는 최대 3개. `ChartSpec`(Pydantic)으로 검증하고 프론트도 렌더 전에 컬럼 존재를 재검증한다. 그래프에 결정적 `visualize` 노드로 추가(정상 최대 12 step).
- **프론트**: Recharts(승인된 의존성). 내보내기는 쿠키 인증 same-origin GET 링크.
- Decimal 은 JSON 에서 문자열이 되므로 API 응답에서 float 로 변환(표시·차트용; 내보내기는 원 값 유지).

## 한계
- 규칙 기반 추천은 의미(예: id 열)를 모른다. 평가 단계(Phase 6)에서 LLM 추천과 비교한다.
- 목록은 오프셋 페이지네이션(대량 기록에서 비효율), 삭제·보관 기능 없음.
- 내보내기·재실행은 요청 동기 처리(최대 1,000행이므로 허용).
- float 변환으로 큰 numeric 은 정밀도가 줄 수 있다(화면 전용).
