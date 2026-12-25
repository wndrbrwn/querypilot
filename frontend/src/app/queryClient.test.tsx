import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { ApiError } from "../api/client";
import { AskPage } from "../pages/AskPage";
import { HistoryPage } from "../pages/HistoryPage";
import { WorkspaceDetailPage } from "../pages/WorkspaceDetailPage";
import { jsonResponse, stubFetchRoutes } from "../test/utils";
import { createQueryClient, shouldRetry } from "./queryClient";

// 실제 앱과 같은 캐시·재시도 설정으로 화면을 오간다
function renderApp(route: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[route]}>
        <Link to="/workspaces/a/history">기록으로</Link>
        <Link to="/workspaces/a/ask">질문으로</Link>
        <Routes>
          <Route path="/workspaces/:workspaceId" element={<WorkspaceDetailPage />} />
          <Route path="/workspaces/:workspaceId/ask" element={<AskPage />} />
          <Route path="/workspaces/:workspaceId/history" element={<HistoryPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const RECORD = {
  id: "r1",
  question: "새 질문",
  status: "success",
  is_favorite: false,
  row_count: 1,
  created_at: "2026-01-01T00:00:00Z",
  sql: "SELECT 1",
  insight: null,
};
const ANSWER = {
  intent: "simple",
  chart_spec: null,
  insight: "답변 완료",
  agent_run_id: "r1",
  clarification: null,
  sql: "SELECT 1",
  columns: ["n"],
  rows: [[1]],
  truncated: false,
  duration_ms: 1,
  attempts: 1,
  plan: null,
};

describe("앱 캐시·재시도 설정", () => {
  it.each([
    ["성공한", () => jsonResponse(ANSWER), "답변 완료"],
    [
      "실패한",
      () => jsonResponse({ error: { code: "SQL_GENERATION_FAILED", message: "질문 실패" } }, 422),
      "질문 실패",
    ],
  ])("%s 질문도 기록 화면에 바로 보인다", async (_label, respond, shown) => {
    let asked = false;
    stubFetchRoutes((url, init) => {
      if (url.endsWith("/query") && init?.method === "POST") {
        asked = true;
        return respond();
      }
      if (url.includes("/analyses")) return jsonResponse({ items: asked ? [RECORD] : [], total: 0 });
      if (url.includes("/dashboards")) return jsonResponse([]);
      return jsonResponse({ id: "a", name: "My WS", role: "owner" });
    });
    renderApp("/workspaces/a/history");
    await screen.findByText("아직 분석 기록이 없습니다.");

    await userEvent.click(screen.getByText("질문으로"));
    await screen.findByText("My WS");
    await userEvent.type(screen.getByLabelText("질문"), "새 질문");
    await userEvent.click(screen.getByRole("button", { name: "질문하기" }));
    await screen.findByText(shown);

    await userEvent.click(screen.getByText("기록으로"));
    expect(await screen.findByText("새 질문")).toBeInTheDocument();
  });

  it("404 는 재시도하지 않고 바로 오류를 보여준다", async () => {
    const fn = stubFetchRoutes(() =>
      jsonResponse({ error: { code: "WORKSPACE_NOT_FOUND", message: "Workspace를 찾을 수 없습니다." } }, 404),
    );
    renderApp("/workspaces/a");
    expect(await screen.findByRole("alert")).toHaveTextContent("Workspace를 찾을 수 없습니다.");
    expect(fn.mock.calls.filter(([url]) => url.endsWith("/workspaces/a"))).toHaveLength(1);
  });

  it("네트워크 실패와 5xx 는 3번까지 재시도한다", () => {
    for (const status of [0, 503]) {
      const error = new ApiError(status, "X", "x");
      expect(shouldRetry(2, error)).toBe(true);
      expect(shouldRetry(3, error)).toBe(false);
    }
  });
});
