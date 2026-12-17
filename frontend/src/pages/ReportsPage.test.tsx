import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { jsonResponse, renderWithProviders, stubFetchRoutes } from "../test/utils";
import { ReportsPage } from "./ReportsPage";

const WS = { id: "abc", name: "WS", role: "owner", created_at: "2026-01-01T00:00:00Z" };

describe("ReportsPage", () => {
  it("보고서 목록과 다운로드 링크를 보여준다", async () => {
    stubFetchRoutes((url) =>
      url.endsWith("/reports")
        ? jsonResponse([{ id: "r1", title: "월간 보고", item_count: 3, created_at: "2026-12-17T00:00:00Z" }])
        : jsonResponse(WS),
    );
    renderWithProviders(
      <Routes>
        <Route path="/workspaces/:workspaceId/reports" element={<ReportsPage />} />
      </Routes>,
      "/workspaces/abc/reports",
    );
    expect(await screen.findByText("월간 보고")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "HTML" })).toHaveAttribute(
      "href",
      "/api/v1/workspaces/abc/reports/r1/export?format=html",
    );
    expect(screen.getByRole("link", { name: "Markdown" })).toBeInTheDocument();
  });
});
