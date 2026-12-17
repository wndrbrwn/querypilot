import { exportUrl } from "../../api/client";

export function ExportLinks({ workspaceId, runId }: { workspaceId: string; runId: string }) {
  const cls = "text-xs text-fg-muted underline-offset-2 hover:text-fg hover:underline";
  return (
    <span className="flex gap-3">
      <a href={exportUrl(workspaceId, runId, "csv")} download className={cls}>
        CSV 내보내기
      </a>
      <a href={exportUrl(workspaceId, runId, "xlsx")} download className={cls}>
        Excel 내보내기
      </a>
    </span>
  );
}
