import { useState } from "react";
import { useParams } from "react-router";

import { useWorkspace } from "../features/data/hooks";
import { useAnalyses, useAnalysisResult, useSetFavorite } from "../features/query/analysisHooks";
import { ExportLinks } from "../features/query/ExportLinks";
import { ResultView } from "../features/query/ResultView";
import { cn } from "../lib/utils";

const STATUS_LABEL = { success: "성공", clarification: "추가 질문", failed: "실패" } as const;

function Detail({ workspaceId, id }: { workspaceId: string; id: string }) {
  const result = useAnalysisResult(workspaceId, id);
  if (result.isPending) return <p className="text-sm text-fg-subtle">결과를 다시 조회하는 중...</p>;
  if (result.error)
    return (
      <p role="alert" className="text-sm text-danger">
        {result.error.message}
      </p>
    );
  return (
    <div className="space-y-2">
      <ResultView columns={result.data.columns} rows={result.data.rows} spec={result.data.chart_spec} />
      <ExportLinks workspaceId={workspaceId} runId={id} />
    </div>
  );
}

export function HistoryPage() {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [openId, setOpenId] = useState<string | null>(null);
  const list = useAnalyses(workspaceId, favoriteOnly);
  const fav = useSetFavorite(workspaceId);
  const canWrite = workspace.data?.role === "owner" || workspace.data?.role === "editor";

  return (
    <div className="space-y-5">
      <div className="flex items-end justify-between">
        <h1 className="text-xl font-semibold tracking-tight">분석 기록</h1>
        <label className="flex items-center gap-2 text-[13px] text-fg-muted">
          <input
            type="checkbox"
            checked={favoriteOnly}
            onChange={(e) => setFavoriteOnly(e.target.checked)}
          />
          즐겨찾기만
        </label>
      </div>

      {list.isPending && <p className="text-sm text-fg-subtle">불러오는 중...</p>}
      {list.error && (
        <p role="alert" className="text-sm text-danger">
          {list.error.message}
        </p>
      )}
      {list.data && list.data.items.length === 0 && (
        <p className="text-sm text-fg-subtle">아직 분석 기록이 없습니다.</p>
      )}

      <ul className="space-y-2">
        {list.data?.items.map((a) => (
          <li key={a.id} className="rounded-md border border-line bg-surface">
            <div className="flex items-start gap-3 p-3">
              <button
                type="button"
                aria-label={a.is_favorite ? "즐겨찾기 해제" : "즐겨찾기"}
                aria-pressed={a.is_favorite}
                disabled={!canWrite || fav.isPending}
                onClick={() => fav.mutate({ id: a.id, value: !a.is_favorite })}
                className={cn(
                  "mt-0.5 text-base leading-none disabled:opacity-50",
                  a.is_favorite ? "text-warn" : "text-fg-subtle hover:text-fg",
                )}
              >
                {a.is_favorite ? "★" : "☆"}
              </button>
              <button
                type="button"
                onClick={() => setOpenId(openId === a.id ? null : a.id)}
                aria-expanded={openId === a.id}
                className="min-w-0 flex-1 text-left"
              >
                <p className="truncate text-sm">{a.question}</p>
                <p className="mt-0.5 text-xs text-fg-subtle">
                  {STATUS_LABEL[a.status]}
                  {a.row_count !== null && ` · ${a.row_count.toLocaleString("ko-KR")}행`}
                  {` · ${new Date(a.created_at).toLocaleString("ko-KR")}`}
                </p>
              </button>
            </div>
            {openId === a.id && (
              <div className="space-y-3 border-t border-line p-3">
                {a.insight && <p className="text-sm text-fg-muted">{a.insight}</p>}
                {a.sql ? (
                  <>
                    <pre className="overflow-x-auto rounded-md border border-line bg-app p-3 font-mono text-[12.5px] text-fg-muted">
                      {a.sql}
                    </pre>
                    <Detail workspaceId={workspaceId} id={a.id} />
                  </>
                ) : (
                  <p className="text-sm text-fg-subtle">실행된 SQL 이 없는 기록입니다.</p>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
