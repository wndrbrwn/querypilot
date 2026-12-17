import { useState } from "react";

import type { ChartSpec } from "../../api/client";
import { cn } from "../../lib/utils";
import { ChartView } from "./ChartView";
import { ResultTable } from "./ResultTable";

/** 결과를 표/차트 탭으로 보여준다. 차트 스펙이 table 이면 표만 보인다. */
export function ResultView({
  columns,
  rows,
  spec,
}: {
  columns: string[];
  rows: unknown[][];
  spec: ChartSpec | null;
}) {
  const hasChart = spec !== null && spec.type !== "table";
  const [tab, setTab] = useState<"table" | "chart">(hasChart ? "chart" : "table");

  return (
    <div className="space-y-2">
      {hasChart && (
        <div role="tablist" aria-label="결과 보기" className="flex gap-1">
          {(["chart", "table"] as const).map((t) => (
            <button
              key={t}
              role="tab"
              type="button"
              aria-selected={tab === t}
              onClick={() => setTab(t)}
              className={cn(
                "h-7 rounded-md px-3 text-[13px]",
                tab === t ? "bg-hover text-fg" : "text-fg-subtle hover:text-fg",
              )}
            >
              {t === "chart" ? "차트" : "표"}
            </button>
          ))}
        </div>
      )}
      {hasChart && tab === "chart" ? (
        <ChartView spec={spec} columns={columns} rows={rows} />
      ) : (
        <ResultTable columns={columns} rows={rows} />
      )}
    </div>
  );
}
