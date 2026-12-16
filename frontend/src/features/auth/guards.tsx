import { Navigate, Outlet } from "react-router";

import { useMe } from "./hooks";

function PageLoading() {
  return <div className="p-8 text-center text-sm text-slate-500">불러오는 중...</div>;
}

export function RequireAuth() {
  const { data, isPending } = useMe();
  if (isPending) return <PageLoading />;
  if (!data) return <Navigate to="/login" replace />;
  return <Outlet />;
}

export function PublicOnly() {
  const { data, isPending } = useMe();
  if (isPending) return <PageLoading />;
  if (data) return <Navigate to="/workspaces" replace />;
  return <Outlet />;
}
