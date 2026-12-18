import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { jsonResponse, renderWithProviders, stubFetchRoutes } from "../test/utils";
import { AskPage } from "./AskPage";

const WS = { id: "abc", name: "My WS", role: "owner", created_at: "2026-01-01T00:00:00Z" };
const ANSWER = {
  intent: "simple",
  chart_spec: { type: "table", x: null, y: [] },
  insight: "주문은 1,500건입니다.",
  agent_run_id: "a1",
  question: "주문 수는?",
  explanation: "주문 건수를 셉니다.",
  clarification: null,
  sql: "SELECT count(*) AS n FROM orders LIMIT 1000",
  columns: ["n"],
  rows: [[1500]],
  truncated: false,
  run_id: "r1",
  duration_ms: 12,
  attempts: 1,
};

function renderPage(ws = WS, answer: object = ANSWER) {
  const fn = stubFetchRoutes((url, init) => {
    if (url.endsWith("/query") && init?.method === "POST") return jsonResponse(answer);
    return jsonResponse(ws);
  });
  renderWithProviders(
    <Routes>
      <Route path="/workspaces/:workspaceId/ask" element={<AskPage />} />
    </Routes>,
    "/workspaces/abc/ask",
  );
  return fn;
}

describe("AskPage", () => {
  it("질문을 보내면 SQL 과 결과 표를 보여준다", async () => {
    const fn = renderPage();
    await screen.findByText("My WS");
    await userEvent.type(screen.getByLabelText("질문"), "주문 수는?");
    await userEvent.click(screen.getByRole("button", { name: "질문하기" }));
    expect(await screen.findByText(/SELECT count/)).toBeInTheDocument();
    expect(screen.getByText("1,500")).toBeInTheDocument();
    expect(screen.getByText("주문은 1,500건입니다.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Excel 내보내기" })).toHaveAttribute(
      "href",
      "/api/v1/workspaces/abc/analyses/a1/export?format=xlsx",
    );
    const post = fn.mock.calls.find((c) => c[1]?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ question: "주문 수는?" });
  });

  it("복합 질문은 분석 계획을 보여준다", async () => {
    renderPage(WS, { ...ANSWER, intent: "complex", plan: ["주문을 지역과 조인한다", "지역별 매출을 비교한다"] });
    await screen.findByText("My WS");
    await userEvent.type(screen.getByLabelText("질문"), "지역별 매출 비교");
    await userEvent.click(screen.getByRole("button", { name: "질문하기" }));
    const plan = await screen.findByRole("list", { name: "분석 계획" });
    expect(plan).toHaveTextContent("주문을 지역과 조인한다");
    expect(plan.querySelectorAll("li")).toHaveLength(2);
  });

  it("계획이 없으면 계획 영역을 그리지 않는다", async () => {
    renderPage();
    await screen.findByText("My WS");
    await userEvent.type(screen.getByLabelText("질문"), "주문 수는?");
    await userEvent.click(screen.getByRole("button", { name: "질문하기" }));
    await screen.findByText(/SELECT count/);
    expect(screen.queryByRole("list", { name: "분석 계획" })).toBeNull();
  });

  it("뷰어는 질문할 수 없다", async () => {
    renderPage({ ...WS, role: "viewer" });
    expect(await screen.findByText("뷰어는 질문할 수 없습니다.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "질문하기" })).toBeDisabled();
  });

  it("서버 오류 메시지를 표시한다", async () => {
    stubFetchRoutes((url, init) =>
      url.endsWith("/query") && init?.method === "POST"
        ? jsonResponse({ error: { code: "LLM_NOT_CONFIGURED", message: "AI 기능이 설정되지 않았습니다." } }, 503)
        : jsonResponse(WS),
    );
    renderWithProviders(
      <Routes>
        <Route path="/workspaces/:workspaceId/ask" element={<AskPage />} />
      </Routes>,
      "/workspaces/abc/ask",
    );
    await screen.findByText("My WS");
    await userEvent.type(screen.getByLabelText("질문"), "x");
    await userEvent.click(screen.getByRole("button", { name: "질문하기" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("AI 기능이 설정되지 않았습니다.");
  });
});
