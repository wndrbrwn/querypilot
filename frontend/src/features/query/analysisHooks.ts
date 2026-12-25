import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../../api/client";

export const analysesKey = (ws: string) => ["workspaces", ws, "analyses"] as const;
const listKey = (ws: string, fav: boolean) => [...analysesKey(ws), fav] as const;

export function useAnalyses(workspaceId: string, favoriteOnly: boolean) {
  return useQuery({
    queryKey: listKey(workspaceId, favoriteOnly),
    queryFn: () => api.listAnalyses(workspaceId, favoriteOnly),
  });
}

export function useAnalysisResult(workspaceId: string, id: string | null) {
  return useQuery({
    queryKey: ["workspaces", workspaceId, "analysis-result", id] as const,
    queryFn: () => api.analysisResult(workspaceId, id as string),
    enabled: id !== null,
  });
}

export function useSetFavorite(workspaceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, value }: { id: string; value: boolean }) =>
      api.setFavorite(workspaceId, id, value),
    onSuccess: () => qc.invalidateQueries({ queryKey: analysesKey(workspaceId) }),
  });
}
