# ADR 0003: Workspace별 분석 schema와 메타데이터 프로파일링

## 결정
- 분석 DB에는 Workspace마다 schema `ws_<uuid hex>` 하나를 만들고, 모든 데이터 소스의 테이블을 그 안에 둔다.
- 앱 DB의 `data_sources → source_tables → source_columns`가 분석 DB 테이블의 메타데이터(컬럼 타입, 결측 비율, 고유값 수, 민감 여부)를 보관한다. Text-to-SQL(Phase 3)의 스키마 컨텍스트와 객체 정책(허용 목록)의 근거가 된다.
- 분석 DB에 들어가는 식별자는 `quote_ident`의 엄격한 정규식(`[a-z_][a-z0-9_]{0,62}`)을 통과한 것만 사용한다. 값은 항상 바인딩 파라미터를 쓴다.
- 민감 컬럼은 이름 기반으로 자동 표시한다(email, phone 등). 이후 LLM 프롬프트에서 샘플값 마스킹에 사용한다.
- 미리보기는 `statement_timeout`(5초)과 행 수 상한(100)을 둔다. 모든 조회는 workspace_id로 필터링하며 비멤버는 404.

## 한계
- 분석 DB 연결은 아직 앱 DB와 같은 계정이다 → Phase 3에서 읽기 전용 롤(`query_reader`)로 교체.
- 민감 컬럼 탐지는 컬럼 이름 휴리스틱이다. 값 기반 탐지는 업로드 단계(배치 E)에서 보강한다.
