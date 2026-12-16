import { Outlet, useNavigate } from "react-router";

import { useLogout, useMe } from "../features/auth/hooks";
import { Button } from "./ui/button";

export function AppLayout() {
  const { data: user } = useMe();
  const logout = useLogout();
  const navigate = useNavigate();

  const onLogout = () => logout.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) });

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-14 max-w-4xl items-center justify-between px-4">
          <span className="text-lg font-bold text-indigo-600">QueryPilot</span>
          <div className="flex items-center gap-3">
            <span className="text-sm text-slate-600">{user?.email}</span>
            <Button size="sm" variant="outline" onClick={onLogout} disabled={logout.isPending}>
              로그아웃
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-4xl p-4 py-8">
        <Outlet />
      </main>
    </div>
  );
}
