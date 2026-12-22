import { useState } from "react";
import { Link, useParams } from "react-router";

import { useAddDashboardItem, useCreateReport, useDashboards } from "../features/assets/hooks";
import { useWorkspace } from "../features/data/hooks";
import { useAnalyses, useAnalysisResult, useSetFavorite } from "../features/query/analysisHooks";
import { ExportLinks } from "../features/query/ExportLinks";
import { ResultView } from "../features/query/ResultView";
import { Button } from "../components/ui/button";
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

function AddToDashboard({ workspaceId, analysisId }: { workspaceId: string; analysisId: string }) {
  const dashboards = useDashboards(workspaceId);
  const add = useAddDashboardItem(workspaceId);
  const [target, setTarget] = useState("");
  if (!dashboards.data || dashboards.data.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <select
        aria-label="대시보드 선택"
        value={target}
        onChange={(e) => setTarget(e.target.value)}
        className="h-8 rounded-md border border-line bg-surface px-2 text-[13px]"
      >
        <option value="">대시보드 선택</option>
        {dashboards.data.map((d) => (
          <option key={d.id} value={d.id}>
            {d.name}
          </option>
        ))}
      </select>
      <Button
        size="sm"
        variant="outline"
        disabled={!target || add.isPending}
        onClick={() => add.mutate({ dashboardId: target, analysisId })}
      >
        대시보드에 추가
      </Button>
      {add.isSuccess && <span className="text-xs text-accent">추가되었습니다.</span>}
      {add.error && (
        <span role="alert" className="text-xs text-danger">
          {add.error.message}
        </span>
      )}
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
  const createReport = useCreateReport(workspaceId);
  const [selected, setSelected] = useState<string[]>([]);
  const [reportTitle, setReportTitle] = useState("");
  const toggle = (id: string) =>
    setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));
  const onCreateReport = () =>
    createReport.mutate(
      { title: reportTitle.trim(), ids: selected },
      { onSuccess: () => { setSelected([]); setReportTitle(""); } },
    );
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

      {canWrite && selected.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-line bg-surface p-3">
          <span className="text-[13px] text-fg-muted">{selected.length}개 선택</span>
          <input
            aria-label="보고서 제목"
            value={reportTitle}
            maxLength={200}
            onChange={(e) => setReportTitle(e.target.value)}
            placeholder="보고서 제목"
            className="h-8 min-w-48 flex-1 rounded-md border border-line bg-app px-2 text-[13px]"
          />
          <Button size="sm" disabled={!reportTitle.trim() || createReport.isPending} onClick={onCreateReport}>
            보고서 만들기
          </Button>
        </div>
      )}
      {createReport.isSuccess && (
        <p className="text-sm text-accent">
          보고서를 만들었습니다.{" "}
          <Link to={`/workspaces/${workspaceId}/reports`} className="underline">
            보고서 목록
          </Link>
        </p>
      )}
      {createReport.error && (
        <p role="alert" className="text-sm text-danger">
          {createReport.error.message}
        </p>
      )}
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
              {canWrite && a.status === "success" && a.sql && (
                <input
                  type="checkbox"
                  aria-label={`보고서에 포함: ${a.question}`}
                  checked={selected.includes(a.id)}
                  onChange={() => toggle(a.id)}
                  className="mt-1"
                />
              )}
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
                    <pre className="whitespace-pre-wrap break-words rounded-md border border-line bg-app p-3 font-mono text-[12.5px] text-fg-muted">
                      {a.sql}
                    </pre>
                    <Detail workspaceId={workspaceId} id={a.id} />
                    {canWrite && a.status === "success" && (
                      <AddToDashboard workspaceId={workspaceId} analysisId={a.id} />
                    )}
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
