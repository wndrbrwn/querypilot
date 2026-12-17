import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { jsonResponse, renderWithProviders, stubFetchRoutes } from "../test/utils";
import { WorkspaceDetailPage } from "./WorkspaceDetailPage";

const WS = { id: "abc", name: "My WS", role: "owner", created_at: "2026-01-01T00:00:00Z" };
const SOURCE = {
  id: "s1",
  name: "샘플 이커머스",
  kind: "sample",
  created_at: "2026-01-01T00:00:00Z",
  tables: [
    {
      id: "t1",
      name: "orders",
      row_count: 1500,
      columns: [
        { id: "c1", name: "id", ordinal: 1, data_type: "integer", null_ratio: 0, distinct_count: 1500, is_sensitive: false },
        { id: "c2", name: "email", ordinal: 2, data_type: "text", null_ratio: 0.1, distinct_count: 10, is_sensitive: true },
      ],
    },
  ],
};

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/workspaces/:workspaceId" element={<WorkspaceDetailPage />} />
    </Routes>,
    "/workspaces/abc",
  );
}

describe("WorkspaceDetailPage", () => {
  it("샘플 데이터를 불러오면 테이블과 컬럼 정보를 보여준다", async () => {
    let loaded = false;
    stubFetchRoutes((url, init) => {
      if (url.endsWith("/data-sources/sample") && init?.method === "POST") {
        loaded = true;
        return jsonResponse(SOURCE, 201);
      }
      if (url.endsWith("/data-sources")) return jsonResponse(loaded ? [SOURCE] : []);
      if (url.includes("/preview")) return jsonResponse({ columns: ["id"], rows: [[1], [2]] });
      return jsonResponse(WS);
    });
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "샘플 데이터 불러오기" }));

    expect(await screen.findByRole("button", { name: /orders/ })).toBeInTheDocument();
    expect(await screen.findByText("민감")).toBeInTheDocument();
    expect(await screen.findByText("10.0%")).toBeInTheDocument();
  });

  it("뷰어에게는 불러오기 버튼 대신 안내를 보여준다", async () => {
    stubFetchRoutes((url) => {
      if (url.endsWith("/data-sources")) return jsonResponse([]);
      return jsonResponse({ ...WS, role: "viewer" });
    });
    renderPage();

    expect(await screen.findByText("뷰어는 데이터를 추가할 수 없습니다.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "샘플 데이터 불러오기" })).not.toBeInTheDocument();
  });
});
