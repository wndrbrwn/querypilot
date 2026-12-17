import type { TableInfo } from "../../api/client";
import { useTablePreview } from "./hooks";

function formatCell(value: unknown) {
  if (value === null || value === undefined) {
    return <span className="italic text-slate-400">NULL</span>;
  }
  return String(value);
}

export function TableDetail({ workspaceId, table }: { workspaceId: string; table: TableInfo }) {
  const preview = useTablePreview(workspaceId, table.id);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">{table.name}</h2>
        <p className="text-sm text-slate-500">
          {table.row_count.toLocaleString("ko-KR")}행 · {table.columns.length}개 컬럼
        </p>
      </div>

      <section className="space-y-2">
        <h3 className="text-sm font-medium text-slate-700">컬럼</h3>
        <div className="overflow-x-auto rounded-md border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500">
              <tr>
                <th className="px-3 py-2">이름</th>
                <th className="px-3 py-2">타입</th>
                <th className="px-3 py-2">결측 비율</th>
                <th className="px-3 py-2">고유값</th>
              </tr>
            </thead>
            <tbody>
              {table.columns.map((c) => (
                <tr key={c.id} className="border-t border-slate-100">
                  <td className="px-3 py-2 font-mono">
                    {c.name}
                    {c.is_sensitive && (
                      <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-800">
                        민감
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">{c.data_type}</td>
                  <td className="px-3 py-2">{(c.null_ratio * 100).toFixed(1)}%</td>
                  <td className="px-3 py-2">{c.distinct_count.toLocaleString("ko-KR")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-2">
        <h3 className="text-sm font-medium text-slate-700">미리보기 (상위 20행)</h3>
        {preview.isPending && <p className="text-sm text-slate-500">불러오는 중...</p>}
        {preview.error && (
          <p role="alert" className="text-sm text-red-600">
            {preview.error.message}
          </p>
        )}
        {preview.data && (
          <div className="overflow-x-auto rounded-md border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500">
                <tr>
                  {preview.data.columns.map((name) => (
                    <th key={name} className="px-3 py-2 font-mono">
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.data.rows.map((row, i) => (
                  <tr key={i} className="border-t border-slate-100">
                    {row.map((cell, j) => (
                      <td key={j} className="whitespace-nowrap px-3 py-2">
                        {formatCell(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
