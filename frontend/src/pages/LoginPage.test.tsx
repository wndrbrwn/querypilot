import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { jsonResponse, renderWithProviders, stubFetch } from "../test/utils";
import { LoginPage } from "./LoginPage";

function renderLogin() {
  return renderWithProviders(
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/workspaces" element={<div>WS PAGE</div>} />
    </Routes>,
    "/login",
  );
}

describe("LoginPage", () => {
  it("올바른 자격 증명을 보내고 Workspace 화면으로 이동한다", async () => {
    const fetchMock = stubFetch(
      jsonResponse({ id: "1", email: "a@example.com", created_at: "2026-01-01T00:00:00Z" }),
    );
    renderLogin();

    await userEvent.type(screen.getByLabelText("이메일"), "a@example.com");
    await userEvent.type(screen.getByLabelText("비밀번호"), "correct-horse-1");
    await userEvent.click(screen.getByRole("button", { name: "로그인" }));

    expect(await screen.findByText("WS PAGE")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/auth/login");
    expect(init.credentials).toBe("include");
    expect(JSON.parse(init.body)).toEqual({ email: "a@example.com", password: "correct-horse-1" });
  });

  it("서버 오류 메시지를 보여준다", async () => {
    stubFetch(
      jsonResponse(
        { error: { code: "INVALID_CREDENTIALS", message: "이메일 또는 비밀번호가 올바르지 않습니다." } },
        401,
      ),
    );
    renderLogin();

    await userEvent.type(screen.getByLabelText("이메일"), "a@example.com");
    await userEvent.type(screen.getByLabelText("비밀번호"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "로그인" }));

    expect(await screen.findByText("이메일 또는 비밀번호가 올바르지 않습니다.")).toBeInTheDocument();
  });
});
