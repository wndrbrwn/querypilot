// 임시 수동 타입입니다. 백엔드 실행 후 `npm run gen:api` 로 FastAPI OpenAPI에서 자동 생성한 파일로 교체됩니다.
export interface components {
  schemas: {
    UserResponse: { id: string; email: string; created_at: string };
    WorkspaceResponse: { id: string; name: string; role: string; created_at: string };
    RegisterRequest: { email: string; password: string };
    LoginRequest: { email: string; password: string };
    WorkspaceCreate: { name: string };
    WorkspaceUpdate: { name: string };
    ColumnResponse: {
      id: string;
      name: string;
      ordinal: number;
      data_type: string;
      null_ratio: number;
      distinct_count: number;
      is_sensitive: boolean;
    };
    TableResponse: { id: string; name: string; row_count: number; columns: components["schemas"]["ColumnResponse"][] };
    DataSourceResponse: {
      id: string;
      name: string;
      kind: string;
      created_at: string;
      tables: components["schemas"]["TableResponse"][];
    };
    PreviewResponse: { columns: string[]; rows: unknown[][] };
  };
}
