import { NavLink, Outlet, useNavigate, useParams } from "react-router";

import { useLogout, useMe } from "../features/auth/hooks";
import { cn } from "../lib/utils";

const navLink = ({ isActive }: { isActive: boolean }) =>
  cn(
    "flex h-7 items-center rounded-md px-2 text-[13px] transition-colors",
    isActive ? "bg-hover text-fg" : "text-fg-muted hover:bg-hover hover:text-fg",
  );

export function AppLayout() {
  const { data: user } = useMe();
  const logout = useLogout();
  const logoutAll = useLogout(true);
  const navigate = useNavigate();
  const { workspaceId } = useParams();

  const onLogout = () =>
    logout.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) });

  const onLogoutAll = () => {
    if (window.confirm("모든 기기에서 로그아웃할까요?")) {
      logoutAll.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) });
    }
  };

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-56 shrink-0 flex-col border-r border-line bg-sidebar p-3">
        <div className="mb-4 flex items-center gap-2 px-2 pt-1">
          <span className="inline-block size-4 rounded bg-gradient-to-br from-accent to-purple-400" />
          <span className="text-sm font-semibold tracking-tight">QueryPilot</span>
        </div>
        <nav aria-label="주 메뉴" className="space-y-0.5">
          <NavLink to="/workspaces" end className={navLink}>
            Workspace
          </NavLink>
        </nav>
        {workspaceId && (
          <nav aria-label="Workspace 메뉴" className="mt-5 space-y-0.5">
            <p className="px-2 pb-1 text-[11px] font-medium uppercase tracking-wider text-fg-subtle">
              현재 Workspace
            </p>
            <NavLink to={`/workspaces/${workspaceId}/ask`} className={navLink}>
              질문
            </NavLink>
            <NavLink to={`/workspaces/${workspaceId}/history`} className={navLink}>
              기록
            </NavLink>
            <NavLink to={`/workspaces/${workspaceId}/dashboards`} className={navLink}>
              대시보드
            </NavLink>
            <NavLink to={`/workspaces/${workspaceId}/reports`} className={navLink}>
              보고서
            </NavLink>
            <NavLink to={`/workspaces/${workspaceId}`} end className={navLink}>
              데이터
            </NavLink>
          </nav>
        )}
        <div className="mt-auto space-y-2 border-t border-line px-2 pt-3">
          <p className="truncate text-xs text-fg-subtle">{user?.email}</p>
          <button
            type="button"
            onClick={onLogout}
            disabled={logout.isPending}
            className="text-xs text-fg-muted hover:text-fg disabled:opacity-50"
          >
            로그아웃
          </button>
          <button
            type="button"
            onClick={onLogoutAll}
            disabled={logoutAll.isPending}
            className="block text-xs text-fg-subtle hover:text-fg disabled:opacity-50"
          >
            모든 기기에서 로그아웃
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-8 py-8">
        <div className="mx-auto max-w-5xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
