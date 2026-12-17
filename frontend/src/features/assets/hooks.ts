import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../../api/client";

const dashKey = (ws: string) => ["workspaces", ws, "dashboards"] as const;
const reportKey = (ws: string) => ["workspaces", ws, "reports"] as const;

export function useDashboards(ws: string) {
  return useQuery({ queryKey: dashKey(ws), queryFn: () => api.listDashboards(ws) });
}

export function useDashboard(ws: string, id: string) {
  return useQuery({ queryKey: [...dashKey(ws), id] as const, queryFn: () => api.getDashboard(ws, id) });
}

export function useDashboardCardResult(ws: string, dashboardId: string, itemId: string) {
  return useQuery({
    queryKey: [...dashKey(ws), dashboardId, "card", itemId] as const,
    queryFn: () => api.dashboardItemResult(ws, dashboardId, itemId),
    retry: false,
  });
}

export function useCreateDashboard(ws: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => api.createDashboard(ws, name),
    onSuccess: () => qc.invalidateQueries({ queryKey: dashKey(ws) }),
  });
}

export function useDeleteDashboard(ws: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteDashboard(ws, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: dashKey(ws) }),
  });
}

export function useAddDashboardItem(ws: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ dashboardId, analysisId }: { dashboardId: string; analysisId: string }) =>
      api.addDashboardItem(ws, dashboardId, analysisId),
    onSuccess: () => qc.invalidateQueries({ queryKey: dashKey(ws) }),
  });
}

export function useRemoveDashboardItem(ws: string, dashboardId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (itemId: string) => api.removeDashboardItem(ws, dashboardId, itemId),
    onSuccess: () => qc.invalidateQueries({ queryKey: dashKey(ws) }),
  });
}

export function useReports(ws: string) {
  return useQuery({ queryKey: reportKey(ws), queryFn: () => api.listReports(ws) });
}

export function useCreateReport(ws: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ title, ids }: { title: string; ids: string[] }) => api.createReport(ws, title, ids),
    onSuccess: () => qc.invalidateQueries({ queryKey: reportKey(ws) }),
  });
}

export function useDeleteReport(ws: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteReport(ws, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: reportKey(ws) }),
  });
}
