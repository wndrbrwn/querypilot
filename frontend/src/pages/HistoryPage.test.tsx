import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { jsonResponse, renderWithProviders, stubFetchRoutes } from "../test/utils";
import { HistoryPage } from "./HistoryPage";

const WS = { id: "abc", name: "WS", role: "owner", created_at: "2026-01-01T00:00:00Z" };
const ITEM = {
  id: "r1",
  question: "지역별 주문",
  status: "success",
  intent: "simple",
  sql: "SELECT 1",
  row_count: 2,
  insight: "경기가 가장 많습니다.",
  chart_spec: { type: "bar", x: "region", y: ["n"] },
  is_favorite: false,
  error_code: null,
  created_at: "2026-12-17T00:00:00Z",
};
const RESULT = {
  columns: ["region", "n"],
  rows: [["경기", 378], ["제주", 364]],
  truncated: false,
  duration_ms: 3,
  chart_spec: { type: "bar", x: "region", y: ["n"] },
};

function setup(role = "owner") {
  const fn = stubFetchRoutes((url, init) => {
    if (url.includes("/analyses/r1/result")) return jsonResponse(RESULT);
    if (url.includes("/analyses/r1") && init?.method === "PATCH")
      return jsonResponse({ ...ITEM, is_favorite: true });
    if (url.includes("/dashboards")) return jsonResponse([{ id: "d1", name: "매출", item_count: 0, created_at: "2026-12-17T00:00:00Z" }]);
    if (url.includes("/analyses")) return jsonResponse({ items: [ITEM], total: 1 });
    return jsonResponse({ ...WS, role });
  });
  renderWithProviders(
    <Routes>
      <Route path="/workspaces/:workspaceId/history" element={<HistoryPage />} />
    </Routes>,
    "/workspaces/abc/history",
  );
  return fn;
}

describe("HistoryPage", () => {
  it("기록을 열면 SQL·차트·내보내기 링크를 보여준다", async () => {
    setup();
    await userEvent.click(await screen.findByText("지역별 주문"));
    expect(await screen.findByText("SELECT 1")).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "bar 차트" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "CSV 내보내기" })).toHaveAttribute(
      "href",
      "/api/v1/workspaces/abc/analyses/r1/export?format=csv",
    );
    await userEvent.click(screen.getByRole("tab", { name: "표" }));
    expect(screen.getByText("경기")).toBeInTheDocument();
  });

  it("즐겨찾기를 토글한다", async () => {
    const fn = setup();
    await userEvent.click(await screen.findByRole("button", { name: "즐겨찾기" }));
    const patch = fn.mock.calls.find((c) => c[1]?.method === "PATCH");
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ is_favorite: true });
  });

  it("뷰어는 즐겨찾기를 바꿀 수 없다", async () => {
    setup("viewer");
    expect(await screen.findByRole("button", { name: "즐겨찾기" })).toBeDisabled();
  });
});

describe("HistoryPage 대시보드/보고서", () => {
  it("선택한 분석으로 보고서를 만든다", async () => {
    const fn = setup();
    await userEvent.click(await screen.findByRole("checkbox", { name: /보고서에 포함/ }));
    await userEvent.type(screen.getByLabelText("보고서 제목"), "월간");
    await userEvent.click(screen.getByRole("button", { name: "보고서 만들기" }));
    const post = fn.mock.calls.find((c) => c[1]?.method === "POST" && String(c[0]).endsWith("/reports"));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ title: "월간", analysis_ids: ["r1"] });
  });

  it("분석을 대시보드에 추가한다", async () => {
    const fn = setup();
    await userEvent.click(await screen.findByText("지역별 주문"));
    await userEvent.selectOptions(await screen.findByLabelText("대시보드 선택"), "d1");
    await userEvent.click(screen.getByRole("button", { name: "대시보드에 추가" }));
    const post = fn.mock.calls.find((c) => String(c[0]).endsWith("/dashboards/d1/items"));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ analysis_id: "r1" });
  });
});
