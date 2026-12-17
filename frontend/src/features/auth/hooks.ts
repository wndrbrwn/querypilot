import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, type User } from "../../api/client";

export const ME_KEY = ["me"] as const;

/** 로그인 상태 조회. 비로그인(401)은 오류가 아니라 null 로 처리합니다. */
export function useMe() {
  return useQuery<User | null>({
    queryKey: ME_KEY,
    queryFn: async () => {
      try {
        return await api.me();
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    retry: false,
    staleTime: 60_000,
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.login,
    onSuccess: (user) => qc.setQueryData(ME_KEY, user),
  });
}

export function useRegister() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.register,
    onSuccess: (user) => qc.setQueryData(ME_KEY, user),
  });
}

export function useLogout(allDevices = false) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: allDevices ? api.logoutAll : api.logout,
    onSuccess: () => {
      qc.clear(); // 이전 사용자의 캐시가 남지 않도록 전부 비웁니다.
      qc.setQueryData(ME_KEY, null);
    },
  });
}
