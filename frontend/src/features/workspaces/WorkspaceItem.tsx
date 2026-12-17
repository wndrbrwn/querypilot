import { useState } from "react";
import { Link } from "react-router";

import type { Workspace } from "../../api/client";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { useRenameWorkspace } from "./hooks";

const ROLE_LABEL: Record<string, string> = { owner: "소유자", editor: "편집자", viewer: "뷰어" };

export function WorkspaceItem({ workspace }: { workspace: Workspace }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(workspace.name);
  const rename = useRenameWorkspace();

  const save = () => {
    const trimmed = name.trim();
    if (!trimmed || trimmed === workspace.name) {
      setEditing(false);
      return;
    }
    rename.mutate({ id: workspace.id, name: trimmed }, { onSuccess: () => setEditing(false) });
  };

  return (
    <li className="flex items-center justify-between gap-4 rounded-md border border-slate-200 bg-white p-4">
      <div className="min-w-0 flex-1">
        {editing ? (
          <div className="flex gap-2">
            <Input
              aria-label="Workspace 이름"
              value={name}
              maxLength={100}
              onChange={(e) => setName(e.target.value)}
            />
            <Button size="sm" onClick={save} disabled={rename.isPending}>
              저장
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
              취소
            </Button>
          </div>
        ) : (
          <Link to={`/workspaces/${workspace.id}`} className="block truncate font-medium hover:underline">
            {workspace.name}
          </Link>
        )}
        {rename.error && (
          <p role="alert" className="mt-1 text-sm text-red-600">
            {rename.error.message}
          </p>
        )}
        <p className="mt-1 text-xs text-slate-500">
          {ROLE_LABEL[workspace.role] ?? workspace.role} ·{" "}
          {new Date(workspace.created_at).toLocaleDateString("ko-KR")}
        </p>
      </div>
      {workspace.role === "owner" && !editing && (
        <Button size="sm" variant="outline" onClick={() => setEditing(true)}>
          이름 변경
        </Button>
      )}
    </li>
  );
}
