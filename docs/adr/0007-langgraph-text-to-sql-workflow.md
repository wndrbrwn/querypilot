# ADR 0007: LangGraph Text-to-SQL 워크플로

## 결정
- `answer_question` 의 수동 루프를 LangGraph(`langgraph`) 그래프로 대체: `intent → generate → validate → execute → analyze`. 노드·간선이 코드에 명시돼 분기와 재시도 한도를 테스트로 증명할 수 있다 (대안인 자율 Agent/Tool-calling 은 예측·통제가 어려워 제외, 지침 4-E).
- **validate·execute 는 LLM 없는 결정적 노드.** 기존 `query_service.validate_step/execute_step`(ADR 0005 경로)을 그대로 호출한다. 에이전트가 이 경로를 우회할 방법이 없다.
- **재시도**: 검증 거부(422)·실행 오류(400)만, 오류 메시지를 LLM 에 알려 `generate` 로 복귀. 최초 1 + 수정 2 = 최대 3회 생성(ADR 0006 의 1회에서 상향, architecture.md 4장 기준). 타임아웃(504)·LLM 장애는 재시도하지 않는다. 그래프 전체 `recursion_limit=20`(정상 최대 경로 11 step).
- **intent 노드**: LLM 1회로 `clarify/simple/complex` 분류. `clarify` 는 SQL 을 만들지 않고 추가 질문 반환. 알 수 없는 값은 `simple`. `complex` 는 이번 배치에서 분류·기록만 하고 처리 경로는 simple 과 같다(분해는 후속 배치). 질문당 LLM 호출이 1회 늘어난다(비용 증가, `llm_calls.purpose` 로 추적).
- **analyze 노드**: 결과 전체가 아니라 상위 20행·컬럼명·총 행 수만 LLM 에 전달. 민감 컬럼(결과 컬럼명이 `is_sensitive` 컬럼과 일치)은 `***` 로 마스킹, 셀은 100자로 절단. 실패해도 이미 얻은 결과는 반환(`insight: null`).
- **기록**: `agent_runs`(상태·intent·시도 수·토큰·소요) / `agent_steps`(노드별 상태·요약·토큰·소요). 프롬프트·결과 원문은 저장하지 않고 짧은 요약(오류 코드, 행 수 등)만 저장. 호출 단위 기록은 `llm_calls`(purpose: intent/text_to_sql/analyze).
- LangGraph 의 체크포인터·LangSmith 는 사용하지 않는다(외부 전송 없음). `langchain-core` 등이 전이 의존성으로 설치되지만 트레이싱 환경변수는 설정하지 않는다.

## 한계
- 별칭 컬럼(`SELECT email AS e`)은 이름 기반 마스킹을 피한다. 인사이트 프롬프트로 나가는 값만의 문제이며 쿼리 결과 자체는 사용자에게 그대로 간다(ADR 0005 한계 유지).
- `agent_runs` 는 요청이 중간에 끊기면 `running` 으로 남는다(정리 작업 미구현).
- 복합 분석 분해, 실행 상태의 중단·재개(Clarify 이후 재개)는 미구현. SSE 진행 상황 스트리밍도 미구현.
- `llm_calls`/`query_runs` 와 `agent_runs` 의 FK 연결은 아직 없다(같은 Workspace·시각으로 추적).
