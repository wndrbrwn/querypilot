import { Navigate, Route, Routes } from "react-router";

import { AppLayout } from "../components/AppLayout";
import { PublicOnly, RequireAuth } from "../features/auth/guards";
import { LoginPage } from "../pages/LoginPage";
import { RegisterPage } from "../pages/RegisterPage";
import { AskPage } from "../pages/AskPage";
import { DashboardDetailPage } from "../pages/DashboardDetailPage";
import { DashboardsPage } from "../pages/DashboardsPage";
import { HistoryPage } from "../pages/HistoryPage";
import { ReportsPage } from "../pages/ReportsPage";
import { WorkspaceDetailPage } from "../pages/WorkspaceDetailPage";
import { WorkspacesPage } from "../pages/WorkspacesPage";

export function App() {
  return (
    <Routes>
      <Route element={<PublicOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route path="/workspaces" element={<WorkspacesPage />} />
          <Route path="/workspaces/:workspaceId" element={<WorkspaceDetailPage />} />
          <Route path="/workspaces/:workspaceId/ask" element={<AskPage />} />
          <Route path="/workspaces/:workspaceId/history" element={<HistoryPage />} />
          <Route path="/workspaces/:workspaceId/dashboards" element={<DashboardsPage />} />
          <Route path="/workspaces/:workspaceId/dashboards/:dashboardId" element={<DashboardDetailPage />} />
          <Route path="/workspaces/:workspaceId/reports" element={<ReportsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/workspaces" replace />} />
    </Routes>
  );
}
