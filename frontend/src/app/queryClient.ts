import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";

const MAX_RETRIES = 3;

/** 4xx 는 다시 보내도 결과가 같으므로 바로 오류를 보여준다. 네트워크 실패·5xx 만 재시도한다. */
export function shouldRetry(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < MAX_RETRIES;
}

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: 30_000, refetchOnWindowFocus: false, retry: shouldRetry },
    },
  });
}
