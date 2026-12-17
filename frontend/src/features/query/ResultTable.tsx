function fmt(v: unknown): string {
  if (v === null || v === undefined) return "NULL";
  if (typeof v === "number") return v.toLocaleString("ko-KR", { maximumFractionDigits: 6 });
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

export function ResultTable({ columns, rows }: { columns: string[]; rows: unknown[][] }) {
  return (
    <div className="max-h-96 overflow-auto rounded-md border border-line">
      <table className="w-full text-left text-[13px]">
        <thead className="sticky top-0 bg-surface text-fg-subtle">
          <tr>
            {columns.map((c) => (
              <th key={c} className="whitespace-nowrap px-3 py-2 font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-line">
              {r.map((v, j) => (
                <td
                  key={j}
                  className={
                    "whitespace-nowrap px-3 py-1.5 " + (v === null ? "text-fg-subtle" : "text-fg-muted")
                  }
                >
                  {fmt(v)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
