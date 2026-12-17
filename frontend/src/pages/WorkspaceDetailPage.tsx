import { useState } from "react";
import { Link, useParams } from "react-router";

import { Button } from "../components/ui/button";
import {
  useDataSources,
  useDeleteDataSource,
  useLoadSample,
  useWorkspace,
} from "../features/data/hooks";
import { TableDetail } from "../features/data/TableDetail";
import { UploadBox } from "../features/data/UploadBox";

export function WorkspaceDetailPage() {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const sources = useDataSources(workspaceId);
  const loadSample = useLoadSample(workspaceId);
  const deleteSource = useDeleteDataSource(workspaceId);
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

  const onDelete = (id: string, name: string) => {
    if (window.confirm(`'${name}' 데이터 소스를 삭제할까요? 포함된 테이블과 데이터가 모두 삭제됩니다.`)) {
      deleteSource.mutate(id);
    }
  };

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

      {sources.data && (
        <div className="grid gap-4 md:grid-cols-2">
          {canWrite ? (
            <UploadBox workspaceId={workspaceId} />
          ) : (
            <p className="rounded-md border border-slate-200 bg-white p-4 text-xs text-slate-500">
              뷰어는 데이터를 추가할 수 없습니다.
            </p>
          )}
          {!hasSample && canWrite && (
            <div className="flex flex-col items-start justify-center gap-2 rounded-md border border-dashed border-slate-300 bg-white p-4">
              <p className="text-sm text-slate-600">
                샘플 이커머스 데이터(주문, 고객, 상품 등)로 바로 시작할 수 있습니다.
              </p>
              <Button onClick={() => loadSample.mutate()} disabled={loadSample.isPending}>
                샘플 데이터 불러오기
              </Button>
              {loadSample.error && (
                <p role="alert" className="text-sm text-red-600">
                  {loadSample.error.message}
                </p>
              )}
            </div>
          )}
        </div>
      )}

      {deleteSource.error && (
        <p role="alert" className="text-sm text-red-600">
          {deleteSource.error.message}
        </p>
      )}

      {tables.length > 0 && current && (
        <div className="grid gap-6 md:grid-cols-[240px_1fr]">
          <nav aria-label="데이터 소스와 테이블" className="space-y-4">
            {sources.data?.map((source) => (
              <div key={source.id} className="space-y-1">
                <div className="flex items-center justify-between px-1">
                  <p className="truncate text-xs font-medium uppercase tracking-wide text-slate-500">
                    {source.name}
                  </p>
                  {canWrite && (
                    <button
                      type="button"
                      aria-label={`${source.name} 삭제`}
                      onClick={() => onDelete(source.id, source.name)}
                      disabled={deleteSource.isPending}
                      className="text-xs text-slate-400 hover:text-red-600"
                    >
                      삭제
                    </button>
                  )}
                </div>
                {source.tables.map((t) => (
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
                    <span className="ml-2 text-xs text-slate-400">
                      {t.row_count.toLocaleString("ko-KR")}
                    </span>
                  </button>
                ))}
              </div>
            ))}
          </nav>
          <TableDetail key={current.id} workspaceId={workspaceId} table={current} />
        </div>
      )}
    </div>
  );
}
