import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../../api/client";

const listKey = (ws: string, fav: boolean) => ["workspaces", ws, "analyses", fav] as const;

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
    onSuccess: () => qc.invalidateQueries({ queryKey: ["workspaces", workspaceId, "analyses"] }),
  });
}
