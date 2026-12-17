import type { components } from "../types/api";

type Schemas = components["schemas"];
export type User = Schemas["UserResponse"];
export type Workspace = Schemas["WorkspaceResponse"];
export type Credentials = Schemas["RegisterRequest"];
export type DataSource = Schemas["DataSourceResponse"];
export type TableInfo = Schemas["TableResponse"];
export type ColumnInfo = Schemas["ColumnResponse"];
export type Preview = Schemas["PreviewResponse"];

export interface AskResult {
  question: string;
  explanation: string;
  clarification: string | null;
  sql: string | null;
  columns: string[];
  rows: unknown[][];
  truncated: boolean;
  intent: string | null;
  insight: string | null;
  chart_spec: ChartSpec | null;
  agent_run_id: string;
  run_id: string | null;
  duration_ms: number | null;
  attempts: number;
}


export interface ChartSpec {
  type: "bar" | "line" | "pie" | "table";
  x: string | null;
  y: string[];
}

export interface AnalysisItem {
  id: string;
  question: string;
  status: "success" | "clarification" | "failed";
  intent: string | null;
  sql: string | null;
  row_count: number | null;
  insight: string | null;
  chart_spec: ChartSpec | null;
  is_favorite: boolean;
  error_code: string | null;
  created_at: string;
}

export interface AnalysisList {
  items: AnalysisItem[];
  total: number;
}

export interface AnalysisResult {
  columns: string[];
  rows: unknown[][];
  truncated: boolean;
  duration_ms: number;
  chart_spec: ChartSpec | null;
}

export interface DashboardSummary {
  id: string;
  name: string;
  item_count: number;
  created_at: string;
}

export interface DashboardItem {
  id: string;
  position: number;
  analysis: AnalysisItem | null;
}

export interface DashboardDetail {
  id: string;
  name: string;
  items: DashboardItem[];
}

export interface ReportSummary {
  id: string;
  title: string;
  item_count: number;
  created_at: string;
}
export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function toApiError(status: number, data: unknown): ApiError {
  const err = (data as { error?: { code?: string; message?: string } } | null)?.error;
  if (err?.code) return new ApiError(status, err.code, err.message ?? "요청에 실패했습니다.");
  if (status === 422) return new ApiError(422, "VALIDATION_ERROR", "입력값을 확인해 주세요.");
  return new ApiError(status, "UNKNOWN_ERROR", "요청에 실패했습니다.");
}

async function parse<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T;
  const data: unknown = await res.json().catch(() => null);
  if (!res.ok) throw toApiError(res.status, data);
  return data as T;
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(`/api/v1${path}`, { credentials: "include", ...init });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "서버에 연결할 수 없습니다.");
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await send(path, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  return parse<T>(res);
}

/** 파일 바이트를 본문으로 그대로 전송합니다(multipart 아님). 파일명은 표시용 쿼리 파라미터. */
async function uploadBytes<T>(path: string, file: File): Promise<T> {
  const res = await send(`${path}?filename=${encodeURIComponent(file.name)}`, {
    method: "POST",
    headers: { "Content-Type": file.type || "application/octet-stream" },
    body: file,
  });
  return parse<T>(res);
}

export const api = {
  register: (body: Credentials) => request<User>("POST", "/auth/register", body),
  login: (body: Credentials) => request<User>("POST", "/auth/login", body),
  logout: () => request<void>("POST", "/auth/logout"),
  logoutAll: () => request<void>("POST", "/auth/logout-all"),
  me: () => request<User>("GET", "/auth/me"),
  getWorkspace: (id: string) => request<Workspace>("GET", `/workspaces/${id}`),
  listWorkspaces: () => request<Workspace[]>("GET", "/workspaces"),
  createWorkspace: (name: string) => request<Workspace>("POST", "/workspaces", { name }),
  renameWorkspace: (id: string, name: string) =>
    request<Workspace>("PATCH", `/workspaces/${id}`, { name }),
  listDataSources: (workspaceId: string) =>
    request<DataSource[]>("GET", `/workspaces/${workspaceId}/data-sources`),
  loadSample: (workspaceId: string) =>
    request<DataSource>("POST", `/workspaces/${workspaceId}/data-sources/sample`),
  previewTable: (workspaceId: string, tableId: string, limit = 20) =>
    request<Preview>("GET", `/workspaces/${workspaceId}/tables/${tableId}/preview?limit=${limit}`),
  uploadFile: (workspaceId: string, file: File) =>
    uploadBytes<DataSource>(`/workspaces/${workspaceId}/data-sources/upload`, file),
  ask: (workspaceId: string, question: string) =>
    request<AskResult>("POST", `/workspaces/${workspaceId}/query`, { question }),
  listAnalyses: (workspaceId: string, favoriteOnly: boolean) =>
    request<AnalysisList>(
      "GET",
      `/workspaces/${workspaceId}/analyses?limit=50${favoriteOnly ? "&favorite=true" : ""}`,
    ),
  setFavorite: (workspaceId: string, id: string, isFavorite: boolean) =>
    request<AnalysisItem>("PATCH", `/workspaces/${workspaceId}/analyses/${id}`, {
      is_favorite: isFavorite,
    }),
  analysisResult: (workspaceId: string, id: string) =>
    request<AnalysisResult>("GET", `/workspaces/${workspaceId}/analyses/${id}/result`),
  listDashboards: (ws: string) => request<DashboardSummary[]>("GET", `/workspaces/${ws}/dashboards`),
  createDashboard: (ws: string, name: string) =>
    request<DashboardSummary>("POST", `/workspaces/${ws}/dashboards`, { name }),
  getDashboard: (ws: string, id: string) =>
    request<DashboardDetail>("GET", `/workspaces/${ws}/dashboards/${id}`),
  deleteDashboard: (ws: string, id: string) =>
    request<void>("DELETE", `/workspaces/${ws}/dashboards/${id}`),
  addDashboardItem: (ws: string, id: string, analysisId: string) =>
    request<DashboardItem>("POST", `/workspaces/${ws}/dashboards/${id}/items`, {
      analysis_id: analysisId,
    }),
  removeDashboardItem: (ws: string, id: string, itemId: string) =>
    request<void>("DELETE", `/workspaces/${ws}/dashboards/${id}/items/${itemId}`),
  dashboardItemResult: (ws: string, id: string, itemId: string) =>
    request<AnalysisResult>("GET", `/workspaces/${ws}/dashboards/${id}/items/${itemId}/result`),
  listReports: (ws: string) => request<ReportSummary[]>("GET", `/workspaces/${ws}/reports`),
  createReport: (ws: string, title: string, analysisIds: string[]) =>
    request<ReportSummary>("POST", `/workspaces/${ws}/reports`, {
      title,
      analysis_ids: analysisIds,
    }),
  deleteReport: (ws: string, id: string) =>
    request<void>("DELETE", `/workspaces/${ws}/reports/${id}`),
  deleteDataSource: (workspaceId: string, sourceId: string) =>
    request<void>("DELETE", `/workspaces/${workspaceId}/data-sources/${sourceId}`),
};

/** 내보내기는 쿠키 인증 GET 이므로 일반 링크로 내려받는다 (same-origin). */
export function exportUrl(workspaceId: string, id: string, format: "csv" | "xlsx"): string {
  return `/api/v1/workspaces/${workspaceId}/analyses/${id}/export?format=${format}`;
}

export function reportExportUrl(workspaceId: string, id: string, format: "md" | "html"): string {
  return `/api/v1/workspaces/${workspaceId}/reports/${id}/export?format=${format}`;
}
