import { describe, expect, it } from "vitest";

import { jsonResponse, stubFetch } from "../test/utils";
import { api, ApiError } from "./client";

describe("api client", () => {
  it("서버 오류 본문을 ApiError 로 변환한다", async () => {
    stubFetch(
      jsonResponse({ error: { code: "EMAIL_ALREADY_REGISTERED", message: "이미 가입된 이메일입니다." } }, 409),
    );
    const err = await api.register({ email: "a@example.com", password: "correct-horse-1" }).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.code).toBe("EMAIL_ALREADY_REGISTERED");
  });

  it("422 는 검증 오류 메시지로 변환한다", async () => {
    stubFetch(jsonResponse({ detail: [] }, 422));
    const err = await api.login({ email: "x", password: "y" }).catch((e) => e);
    expect(err.code).toBe("VALIDATION_ERROR");
  });

  it("204 는 undefined 를 반환한다", async () => {
    stubFetch(jsonResponse(null, 204));
    await expect(api.logout()).resolves.toBeUndefined();
  });

  it("네트워크 실패는 NETWORK_ERROR 로 변환한다", async () => {
    const { vi } = await import("vitest");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")));
    const err = await api.me().catch((e) => e);
    expect(err.code).toBe("NETWORK_ERROR");
  });
});
