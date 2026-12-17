import { useState } from "react";
import { Link, useParams } from "react-router";

import { Button } from "../components/ui/button";
import { useDataSources, useLoadSample, useWorkspace } from "../features/data/hooks";
import { TableDetail } from "../features/data/TableDetail";

export function WorkspaceDetailPage() {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const sources = useDataSources(workspaceId);
  const loadSample = useLoadSample(workspaceId);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  if (workspace.isPending) return <p className="text-sm text-slate-500">불러오는 중...</p>;
  if (workspace.error || !workspace.data) {
    return (
      <div className="space-y-3">
        <p role="alert" className="text-sm text-red-600">
          {workspace.error?.message ?? "Workspace를 찾을 수 없습니다."}
        </p>
        <Link to="/workspaces" className="text-sm text-indigo-600 hover:underline">
          ← Workspace 목록
        </Link>
      </div>
    );
  }

  const canWrite = workspace.data.role === "owner" || workspace.data.role === "editor";
  const tables = sources.data?.flatMap((s) => s.tables) ?? [];
  const current = tables.find((t) => t.id === selectedId) ?? tables[0] ?? null;
  const hasSample = sources.data?.some((s) => s.kind === "sample") ?? false;

  return (
    <div className="space-y-6">
      <div>
        <Link to="/workspaces" className="text-sm text-indigo-600 hover:underline">
          ← Workspace 목록
        </Link>
        <h1 className="mt-1 text-2xl font-semibold">{workspace.data.name}</h1>
      </div>

      {sources.isPending && <p className="text-sm text-slate-500">불러오는 중...</p>}
      {sources.error && (
        <p role="alert" className="text-sm text-red-600">
          {sources.error.message}
        </p>
      )}

      {sources.data && !hasSample && (
        <div className="rounded-md border border-dashed border-slate-300 bg-white p-6 text-center">
          <p className="mb-3 text-sm text-slate-600">
            {tables.length === 0 ? "아직 데이터가 없습니다. " : ""}
            샘플 이커머스 데이터(주문, 고객, 상품 등)로 바로 시작할 수 있습니다.
          </p>
          {canWrite ? (
            <Button onClick={() => loadSample.mutate()} disabled={loadSample.isPending}>
              샘플 데이터 불러오기
            </Button>
          ) : (
            <p className="text-xs text-slate-500">뷰어는 데이터를 추가할 수 없습니다.</p>
          )}
          {loadSample.error && (
            <p role="alert" className="mt-2 text-sm text-red-600">
              {loadSample.error.message}
            </p>
          )}
        </div>
      )}

      {tables.length > 0 && current && (
        <div className="grid gap-6 md:grid-cols-[220px_1fr]">
          <nav aria-label="테이블 목록" className="space-y-1">
            {tables.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setSelectedId(t.id)}
                aria-current={t.id === current.id ? "true" : undefined}
                className={
                  "flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm " +
                  (t.id === current.id
                    ? "bg-indigo-50 font-medium text-indigo-700"
                    : "text-slate-700 hover:bg-slate-100")
                }
              >
                <span className="truncate">{t.name}</span>
                <span className="ml-2 text-xs text-slate-400">{t.row_count.toLocaleString("ko-KR")}</span>
              </button>
            ))}
          </nav>
          <TableDetail key={current.id} workspaceId={workspaceId} table={current} />
        </div>
      )}
    </div>
  );
}
