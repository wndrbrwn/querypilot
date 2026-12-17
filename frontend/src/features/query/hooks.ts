import { useMutation } from "@tanstack/react-query";

import { api } from "../../api/client";

export function useAsk(workspaceId: string) {
  return useMutation({ mutationFn: (question: string) => api.ask(workspaceId, question) });
}
