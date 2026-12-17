import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { jsonResponse, renderWithProviders, stubFetchRoutes } from "../test/utils";
import { DashboardDetailPage } from "./DashboardDetailPage";

const WS = { id: "abc", name: "WS", role: "owner", created_at: "2026-01-01T00:00:00Z" };
const analysis = (id: string, q: string) => ({
  id, question: q, status: "success", intent: "simple", sql: "SELECT 1", row_count: 1, insight: null,
  chart_spec: null, is_favorite: false, error_code: null, created_at: "2026-12-17T00:00:00Z",
});
const DASH = {
  id: "d1",
  name: "매출 대시보드",
  items: [
    { id: "i1", position: 1, analysis: analysis("a1", "정상 카드") },
    { id: "i2", position: 2, analysis: analysis("a2", "깨진 카드") },
  ],
};

function setup(role = "owner") {
  const fn = stubFetchRoutes((url, init) => {
    if (url.endsWith("/items/i1/result"))
      return jsonResponse({ columns: ["n"], rows: [[42]], truncated: false, duration_ms: 1, chart_spec: null });
    if (url.endsWith("/items/i2/result"))
      return jsonResponse({ error: { code: "TABLE_NOT_ALLOWED", message: "허용되지 않은 테이블입니다." } }, 422);
    if (url.endsWith("/items/i2") && init?.method === "DELETE") return jsonResponse(null, 204);
    if (url.endsWith("/dashboards/d1")) return jsonResponse(DASH);
    return jsonResponse({ ...WS, role });
  });
  renderWithProviders(
    <Routes>
      <Route path="/workspaces/:workspaceId/dashboards/:dashboardId" element={<DashboardDetailPage />} />
    </Routes>,
    "/workspaces/abc/dashboards/d1",
  );
  return fn;
}

describe("DashboardDetailPage", () => {
  it("카드별로 결과를 보여주고 실패한 카드만 오류를 표시한다", async () => {
    setup();
    expect(await screen.findByText("매출 대시보드")).toBeInTheDocument();
    expect(await screen.findByText("42")).toBeInTheDocument();
    expect(await screen.findByRole("alert")).toHaveTextContent("허용되지 않은 테이블입니다.");
    expect(screen.getByText("정상 카드")).toBeInTheDocument();
  });

  it("카드를 제거한다", async () => {
    const fn = setup();
    const buttons = await screen.findAllByRole("button", { name: "카드 제거" });
    await userEvent.click(buttons[1]);
    expect(fn.mock.calls.some((c) => c[1]?.method === "DELETE" && String(c[0]).endsWith("/items/i2"))).toBe(true);
  });

  it("뷰어에게는 제거 버튼이 없다", async () => {
    setup("viewer");
    await screen.findByText("정상 카드");
    expect(screen.queryByRole("button", { name: "카드 제거" })).toBeNull();
  });
});
