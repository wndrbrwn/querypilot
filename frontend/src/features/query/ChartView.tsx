import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Cell,
} from "recharts";

import type { ChartSpec } from "../../api/client";

// 다크 테마용 팔레트 (index.css 의 accent 계열 + 보조색)
const COLORS = ["#6e72e4", "#4fb5a6", "#e5b45a", "#d97aa8", "#6aa7e8", "#9a8bd9", "#e08a5b", "#8fc063"];
const AXIS = { stroke: "#7d828c", fontSize: 12 };

// 축은 "1.5억"처럼 줄여 잘리지 않게, 툴팁은 자릿수 구분된 원래 값으로 표시한다
const compact = new Intl.NumberFormat("ko-KR", { notation: "compact", maximumFractionDigits: 2 });
const formatTick = (v: number) => compact.format(v);
const formatValue = (v: unknown) => (typeof v === "number" ? v.toLocaleString("ko-KR") : String(v));

function toData(spec: ChartSpec, columns: string[], rows: unknown[][]) {
  const idx = (name: string) => columns.indexOf(name);
  const xi = idx(spec.x ?? "");
  return rows.map((r) => {
    const o: Record<string, unknown> = { [spec.x as string]: r[xi] === null ? "NULL" : String(r[xi]) };
    for (const y of spec.y) {
      const v = Number(r[idx(y)]);
      o[y] = Number.isFinite(v) ? v : 0;
    }
    return o;
  });
}

export function ChartView({
  spec,
  columns,
  rows,
}: {
  spec: ChartSpec;
  columns: string[];
  rows: unknown[][];
}) {
  // 서버 스펙이라도 화면에 그리기 전에 컬럼 존재를 한 번 더 검증한다
  const valid =
    spec.type !== "table" &&
    spec.x !== null &&
    spec.y.length > 0 &&
    [spec.x, ...spec.y].every((c) => columns.includes(c));
  if (!valid) return <p className="text-sm text-fg-subtle">이 결과는 차트로 표시할 수 없습니다.</p>;

  const data = toData(spec, columns, rows);
  const tooltip = {
    formatter: formatValue,
    contentStyle: { background: "#141518", border: "1px solid #25272c", borderRadius: 6, fontSize: 12 },
    itemStyle: { color: "#eceef1" },
    labelStyle: { color: "#b4b8c0" },
  };
  const x = spec.x as string;

  return (
    <div role="img" aria-label={`${spec.type} 차트`} className="h-80 w-full rounded-md border border-line bg-surface p-3">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        {spec.type === "pie" ? (
          <PieChart>
            <Pie data={data} dataKey={spec.y[0]} nameKey={x} outerRadius="80%" stroke="#141518">
              {data.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip {...tooltip} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
          </PieChart>
        ) : spec.type === "line" ? (
          <LineChart data={data}>
            <CartesianGrid stroke="#25272c" vertical={false} />
            <XAxis dataKey={x} {...AXIS} />
            <YAxis {...AXIS} tickFormatter={formatTick} />
            <Tooltip {...tooltip} />
            {spec.y.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
            {spec.y.map((y, i) => (
              <Line key={y} type="monotone" dataKey={y} stroke={COLORS[i]} dot={false} strokeWidth={2} />
            ))}
          </LineChart>
        ) : (
          <BarChart data={data}>
            <CartesianGrid stroke="#25272c" vertical={false} />
            <XAxis dataKey={x} {...AXIS} />
            <YAxis {...AXIS} tickFormatter={formatTick} />
            <Tooltip {...tooltip} cursor={{ fill: "#ffffff0d" }} />
            {spec.y.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
            {spec.y.map((y, i) => (
              <Bar key={y} dataKey={y} fill={COLORS[i]} radius={[3, 3, 0, 0]} />
            ))}
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
