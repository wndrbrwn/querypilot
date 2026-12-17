import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../../api/client";

export const dataSourcesKey = (workspaceId: string) =>
  ["workspaces", workspaceId, "data-sources"] as const;

export function useWorkspace(workspaceId: string) {
  return useQuery({
    queryKey: ["workspaces", workspaceId] as const,
    queryFn: () => api.getWorkspace(workspaceId),
  });
}

export function useDataSources(workspaceId: string) {
  return useQuery({
    queryKey: dataSourcesKey(workspaceId),
    queryFn: () => api.listDataSources(workspaceId),
  });
}

export function useLoadSample(workspaceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.loadSample(workspaceId),
    onSuccess: () => qc.invalidateQueries({ queryKey: dataSourcesKey(workspaceId) }),
  });
}

export function useUploadFile(workspaceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => api.uploadFile(workspaceId, file),
    onSuccess: () => qc.invalidateQueries({ queryKey: dataSourcesKey(workspaceId) }),
  });
}

export function useDeleteDataSource(workspaceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sourceId: string) => api.deleteDataSource(workspaceId, sourceId),
    onSuccess: () => qc.invalidateQueries({ queryKey: dataSourcesKey(workspaceId) }),
  });
}

export function useTablePreview(workspaceId: string, tableId: string | null) {
  return useQuery({
    queryKey: ["workspaces", workspaceId, "preview", tableId] as const,
    queryFn: () => api.previewTable(workspaceId, tableId as string),
    enabled: tableId !== null,
  });
}
