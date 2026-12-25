import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api } from "../../api/client";
import { analysesKey } from "./analysisHooks";

export function useAsk(workspaceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (question: string) => api.ask(workspaceId, question),
    // 실패한 질문도 기록에 남으므로 성공 여부와 관계없이 목록을 갱신한다
    onSettled: () => qc.invalidateQueries({ queryKey: analysesKey(workspaceId) }),
  });
}
