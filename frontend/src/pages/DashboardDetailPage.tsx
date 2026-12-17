import { Link, useParams } from "react-router";

import type { DashboardItem } from "../api/client";
import { useWorkspace } from "../features/data/hooks";
import {
  useDashboard,
  useDashboardCardResult,
  useRemoveDashboardItem,
} from "../features/assets/hooks";
import { ResultView } from "../features/query/ResultView";

function Card({
  workspaceId,
  dashboardId,
  item,
  canWrite,
  onRemove,
}: {
  workspaceId: string;
  dashboardId: string;
  item: DashboardItem;
  canWrite: boolean;
  onRemove: () => void;
}) {
  const result = useDashboardCardResult(workspaceId, dashboardId, item.id);
  return (
    <section aria-label={item.analysis?.question ?? "삭제된 분석"} className="space-y-2 rounded-md border border-line bg-surface p-3">
      <div className="flex items-start justify-between gap-2">
        <h2 className="text-sm font-medium">{item.analysis?.question ?? "삭제된 분석"}</h2>
        {canWrite && (
          <button type="button" onClick={onRemove} className="shrink-0 text-xs text-fg-subtle hover:text-danger">
            카드 제거
          </button>
        )}
      </div>
      {result.isPending && <p className="text-sm text-fg-subtle">불러오는 중...</p>}
      {result.error && (
        <p role="alert" className="text-sm text-danger">
          이 카드의 데이터를 불러올 수 없습니다: {result.error.message}
        </p>
      )}
      {result.data && (
        <ResultView columns={result.data.columns} rows={result.data.rows} spec={result.data.chart_spec} />
      )}
    </section>
  );
}

export function DashboardDetailPage() {
  const { workspaceId = "", dashboardId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const dash = useDashboard(workspaceId, dashboardId);
  const remove = useRemoveDashboardItem(workspaceId, dashboardId);
  const canWrite = workspace.data?.role === "owner" || workspace.data?.role === "editor";

  if (dash.isPending) return <p className="text-sm text-fg-subtle">불러오는 중...</p>;
  if (dash.error || !dash.data)
    return (
      <p role="alert" className="text-sm text-danger">
        {dash.error?.message ?? "대시보드를 찾을 수 없습니다."}
      </p>
    );

  return (
    <div className="space-y-5">
      <div>
        <Link to={`/workspaces/${workspaceId}/dashboards`} className="text-xs text-accent hover:underline">
          ← 대시보드 목록
        </Link>
        <h1 className="mt-1 text-xl font-semibold tracking-tight">{dash.data.name}</h1>
      </div>
      {dash.data.items.length === 0 && (
        <p className="text-sm text-fg-subtle">카드가 없습니다. 분석 기록에서 추가하세요.</p>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        {dash.data.items.map((item) => (
          <Card
            key={item.id}
            workspaceId={workspaceId}
            dashboardId={dashboardId}
            item={item}
            canWrite={canWrite}
            onRemove={() => remove.mutate(item.id)}
          />
        ))}
      </div>
    </div>
  );
}
