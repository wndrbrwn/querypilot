import { useState, type FormEvent } from "react";
import { useParams } from "react-router";

import { Button } from "../components/ui/button";
import { useWorkspace } from "../features/data/hooks";
import { useAsk } from "../features/query/hooks";
import { ExportLinks } from "../features/query/ExportLinks";
import { ResultView } from "../features/query/ResultView";

const MAX = 500;

export function AskPage() {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const ask = useAsk(workspaceId);
  const [question, setQuestion] = useState("");

  const canAsk = workspace.data?.role === "owner" || workspace.data?.role === "editor";
  const trimmed = question.trim();

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (trimmed && !ask.isPending) ask.mutate(trimmed);
  };

  const result = ask.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">질문</h1>
        <p className="mt-1 text-fg-subtle">{workspace.data?.name}</p>
      </div>

      <form onSubmit={onSubmit} className="space-y-2">
        <label htmlFor="question" className="sr-only">
          질문
        </label>
        <textarea
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={MAX}
          rows={3}
          disabled={!canAsk}
          placeholder="예: 지난 3개월 동안 매출이 가장 많이 증가한 상품 5개를 보여줘"
          className="w-full resize-none rounded-md border border-line bg-surface p-3 text-sm placeholder:text-fg-subtle focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50"
        />
        <div className="flex items-center justify-between">
          <span className="text-xs text-fg-subtle">
            {canAsk || !workspace.data ? `${question.length}/${MAX}` : "뷰어는 질문할 수 없습니다."}
          </span>
          <Button type="submit" disabled={!canAsk || !trimmed || ask.isPending}>
            {ask.isPending ? "분석 중..." : "질문하기"}
          </Button>
        </div>
      </form>

      {ask.error && (
        <p role="alert" className="rounded-md border border-line bg-surface p-3 text-sm text-danger">
          {ask.error.message}
        </p>
      )}

      {result?.clarification && (
        <div className="rounded-md border border-line bg-accent-soft p-3 text-sm">
          <p className="mb-1 text-xs font-medium text-accent">추가 질문</p>
          {result.clarification}
        </div>
      )}

      {result && !result.clarification && (
        <section aria-label="분석 결과" className="space-y-4">
          {result.insight && (
            <div className="rounded-md border border-line bg-accent-soft p-3 text-sm">
              <p className="mb-1 text-xs font-medium text-accent">인사이트</p>
              {result.insight}
            </div>
          )}
          {result.explanation && <p className="text-fg-muted">{result.explanation}</p>}
          {result.plan && result.plan.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wider text-fg-subtle">
                분석 계획
              </p>
              <ol aria-label="분석 계획" className="list-decimal space-y-0.5 pl-5 text-sm text-fg-muted">
                {result.plan.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ol>
            </div>
          )}
          {result.sql && (
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wider text-fg-subtle">
                실행된 SQL
              </p>
              <pre className="whitespace-pre-wrap break-words rounded-md border border-line bg-surface p-3 font-mono text-[12.5px] text-fg-muted">
                {result.sql}
              </pre>
            </div>
          )}
          {result.attempts > 1 && (
            <p className="text-xs text-warn">첫 SQL 이 실패해 AI 가 {result.attempts - 1}회 자동 수정했습니다.</p>
          )}
          <ResultView key={result.agent_run_id} columns={result.columns} rows={result.rows} spec={result.chart_spec} />
          <p className="text-xs text-fg-subtle">
            {result.rows.length.toLocaleString("ko-KR")}행
            {result.truncated && " (행 수 제한으로 일부만 표시)"}
            {result.duration_ms !== null && ` · ${result.duration_ms}ms`}
          </p>
          <p className="text-xs">
            <ExportLinks workspaceId={workspaceId} runId={result.agent_run_id} />
          </p>
        </section>
      )}
    </div>
  );
}
