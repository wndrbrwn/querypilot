import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";

import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { useWorkspace } from "../features/data/hooks";
import { useCreateDashboard, useDashboards, useDeleteDashboard } from "../features/assets/hooks";

export function DashboardsPage() {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);
  const list = useDashboards(workspaceId);
  const create = useCreateDashboard(workspaceId);
  const del = useDeleteDashboard(workspaceId);
  const [name, setName] = useState("");
  const canWrite = workspace.data?.role === "owner" || workspace.data?.role === "editor";

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim()) create.mutate(name.trim(), { onSuccess: () => setName("") });
  };

  return (
    <div className="space-y-5">
      <h1 className="text-xl font-semibold tracking-tight">대시보드</h1>
      {canWrite && (
        <form onSubmit={onSubmit} className="flex gap-2">
          <Input
            aria-label="새 대시보드 이름"
            placeholder="새 대시보드 이름"
            value={name}
            maxLength={100}
            onChange={(e) => setName(e.target.value)}
          />
          <Button type="submit" disabled={!name.trim() || create.isPending}>
            만들기
          </Button>
        </form>
      )}
      {(create.error || del.error) && (
        <p role="alert" className="text-sm text-danger">
          {(create.error ?? del.error)?.message}
        </p>
      )}
      {list.isPending && <p className="text-sm text-fg-subtle">불러오는 중...</p>}
      {list.data?.length === 0 && (
        <p className="text-sm text-fg-subtle">
          대시보드가 없습니다. 만든 뒤 분석 기록에서 카드를 추가하세요.
        </p>
      )}
      <ul className="space-y-2">
        {list.data?.map((d) => (
          <li key={d.id} className="flex items-center justify-between rounded-md border border-line bg-surface p-3">
            <Link to={`/workspaces/${workspaceId}/dashboards/${d.id}`} className="min-w-0 flex-1">
              <p className="truncate text-sm">{d.name}</p>
              <p className="text-xs text-fg-subtle">카드 {d.item_count}개</p>
            </Link>
            {canWrite && (
              <button
                type="button"
                aria-label={`${d.name} 삭제`}
                className="text-xs text-fg-subtle hover:text-danger"
                onClick={() => window.confirm(`'${d.name}' 대시보드를 삭제할까요?`) && del.mutate(d.id)}
              >
                삭제
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
