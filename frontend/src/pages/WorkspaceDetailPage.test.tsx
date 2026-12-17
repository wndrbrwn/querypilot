import userEvent from "@testing-library/user-event";
import { screen, waitFor } from "@testing-library/react";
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

  it("CSV 파일을 선택하면 파일 바이트를 filename 쿼리와 함께 업로드한다", async () => {
    let uploaded = false;
    const fetchMock = stubFetchRoutes((url, init) => {
      if (url.includes("/data-sources/upload") && init?.method === "POST") {
        uploaded = true;
        return jsonResponse(SOURCE, 201);
      }
      if (url.endsWith("/data-sources")) return jsonResponse(uploaded ? [SOURCE] : []);
      if (url.includes("/preview")) return jsonResponse({ columns: ["id"], rows: [[1]] });
      return jsonResponse(WS);
    });
    renderPage();

    const file = new File(["id,name\n1,a\n"], "sales data.csv", { type: "text/csv" });
    await userEvent.upload(await screen.findByLabelText("CSV / Excel 파일 업로드"), file);

    expect(await screen.findByRole("button", { name: /orders/ })).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/upload"));
    expect(call?.[0]).toBe("/api/v1/workspaces/abc/data-sources/upload?filename=sales%20data.csv");
    expect(call?.[1]?.method).toBe("POST");
    expect(call?.[1]?.credentials).toBe("include");
    expect(call?.[1]?.body).toBe(file);
  });

  it("허용되지 않는 확장자는 서버로 보내지 않고 안내한다", async () => {
    const fetchMock = stubFetchRoutes((url) => {
      if (url.endsWith("/data-sources")) return jsonResponse([]);
      return jsonResponse(WS);
    });
    renderPage();

    const input = await screen.findByLabelText("CSV / Excel 파일 업로드");
    // accept 속성 필터를 우회하는 경우를 흉내 내기 위해 applyAccept 를 끈다
    const user = userEvent.setup({ applyAccept: false });
    await user.upload(input, new File(["x"], "evil.exe"));

    expect(await screen.findByText("CSV(.csv) 또는 Excel(.xlsx) 파일만 업로드할 수 있습니다.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/upload"))).toBe(false);
  });

  it("데이터 소스 삭제는 확인 후 DELETE 를 호출한다", async () => {
    const { vi } = await import("vitest");
    vi.stubGlobal("confirm", vi.fn(() => true));
    let deleted = false;
    const fetchMock = stubFetchRoutes((url, init) => {
      if (init?.method === "DELETE") {
        deleted = true;
        return jsonResponse(null, 204);
      }
      if (url.endsWith("/data-sources")) return jsonResponse(deleted ? [] : [SOURCE]);
      if (url.includes("/preview")) return jsonResponse({ columns: ["id"], rows: [[1]] });
      return jsonResponse(WS);
    });
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "샘플 이커머스 삭제" }));

    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, i]) => i?.method === "DELETE")).toBe(true),
    );
    const del = fetchMock.mock.calls.find(([, i]) => i?.method === "DELETE");
    expect(del?.[0]).toBe("/api/v1/workspaces/abc/data-sources/s1");
  });
});

