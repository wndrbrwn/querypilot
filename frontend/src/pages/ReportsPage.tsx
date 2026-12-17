import { Link, useParams } from "react-router";

import { reportExportUrl } from "../api/client";
import { useWorkspace } from "../features/data/hooks";
import { useDeleteReport, useReports } from "../features/assets/hooks";

export function ReportsPage() {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const list = useReports(workspaceId);
  const del = useDeleteReport(workspaceId);
  const canWrite = workspace.data?.role === "owner" || workspace.data?.role === "editor";
  const link = "text-xs text-fg-muted underline-offset-2 hover:text-fg hover:underline";

  return (
    <div className="space-y-5">
      <h1 className="text-xl font-semibold tracking-tight">보고서</h1>
      <p className="text-sm text-fg-subtle">
        <Link to={`/workspaces/${workspaceId}/history`} className="text-accent hover:underline">
          분석 기록
        </Link>
        에서 분석을 선택해 보고서를 만들 수 있습니다.
      </p>
      {del.error && (
        <p role="alert" className="text-sm text-danger">
          {del.error.message}
        </p>
      )}
      {list.isPending && <p className="text-sm text-fg-subtle">불러오는 중...</p>}
      {list.data?.length === 0 && <p className="text-sm text-fg-subtle">보고서가 없습니다.</p>}
      <ul className="space-y-2">
        {list.data?.map((r) => (
          <li key={r.id} className="flex items-center justify-between gap-3 rounded-md border border-line bg-surface p-3">
            <div className="min-w-0">
              <p className="truncate text-sm">{r.title}</p>
              <p className="text-xs text-fg-subtle">
                분석 {r.item_count}개 · {new Date(r.created_at).toLocaleString("ko-KR")}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <a href={reportExportUrl(workspaceId, r.id, "md")} download className={link}>
                Markdown
              </a>
              <a href={reportExportUrl(workspaceId, r.id, "html")} download className={link}>
                HTML
              </a>
              {canWrite && (
                <button
                  type="button"
                  aria-label={`${r.title} 삭제`}
                  className="text-xs text-fg-subtle hover:text-danger"
                  onClick={() => window.confirm(`'${r.title}' 보고서를 삭제할까요?`) && del.mutate(r.id)}
                >
                  삭제
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
