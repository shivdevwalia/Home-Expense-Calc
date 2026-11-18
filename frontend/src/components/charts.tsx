"use client";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  Legend,
} from "recharts";
import { type ChartPoint, type Slice, rupees, monthLabel } from "@/lib/types";
const colors = ["#9bb87c", "#b4acd5", "#e3bd98", "#83b4bf", "#d6a9b2"];
export function SpendingChart({
  points,
  onSelect,
}: {
  points: ChartPoint[];
  onSelect?: (p: string) => void;
}) {
  return (
    <div
      className="h-64 w-full"
      role="img"
      aria-label="Monthly household expenses"
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={points.map((x) => ({ ...x, amount: Number(x.amount) }))}
        >
          <CartesianGrid vertical={false} stroke="#edf0e7" />
          <XAxis
            dataKey="period"
            tickFormatter={(p) => monthLabel(p).split(" ")[0]}
            tick={{ fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            width={52}
            tick={{ fontSize: 10 }}
            tickFormatter={(v) => `${Number(v) / 1000}k`}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            formatter={(v) => rupees(Number(v))}
            labelFormatter={(p) => monthLabel(String(p))}
          />
          <Bar
            dataKey="amount"
            fill="#91aa72"
            radius={[5, 5, 0, 0]}
            onClick={(_entry, index) => onSelect?.(points[index].period)}
            cursor={onSelect ? "pointer" : "default"}
          />
        </BarChart>
      </ResponsiveContainer>
      <div className="sr-only">
        {points.map((p) => (
          <button key={p.period} onClick={() => onSelect?.(p.period)}>
            {monthLabel(p.period)}: {rupees(p.amount)}
          </button>
        ))}
      </div>
    </div>
  );
}
export function CategoryChart({
  items,
  onSelect,
  total,
}: {
  items: Slice[];
  total?: string;
  onSelect?: (name: string) => void;
}) {
  if (!items.length)
    return (
      <p className="muted py-14 text-center">
        Your first expense will appear here.
      </p>
    );
  return (
    <div className="flex flex-wrap items-center justify-center gap-5">
      <div
        className="relative h-52 w-52"
        role="img"
        aria-label="Expense category breakdown"
      >
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={items.map((x) => ({ ...x, amount: Number(x.amount) }))}
              dataKey="amount"
              nameKey="name"
              innerRadius={57}
              outerRadius={85}
              paddingAngle={2}
              onClick={(entry) => onSelect?.(String(entry.name))}
            >
              {items.map((x, i) => (
                <Cell
                  key={x.name}
                  fill={colors[i % colors.length]}
                  cursor="pointer"
                />
              ))}
            </Pie>
            <Tooltip formatter={(v) => rupees(Number(v))} />
          </PieChart>
        </ResponsiveContainer>
        {total && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-[9px] text-[#8b9780]">TOTAL EXPENSES</span>
            <strong className="mt-1 text-lg tracking-tight">
              {rupees(total)}
            </strong>
          </div>
        )}
      </div>
      <div className="min-w-44 flex-1 space-y-3">
        {items.map((x, i) => (
          <button
            key={x.name}
            className="flex w-full items-center gap-2 text-left text-xs"
            title={`${x.name}: ${rupees(x.amount)} (${x.share || "0.0"}%)`}
            onClick={() => onSelect?.(x.name)}
          >
            <span
              className="h-2.5 w-2.5 rounded"
              style={{ background: colors[i % colors.length] }}
            />
            {x.name}
            <strong className="ml-auto">{rupees(x.amount)}</strong>
          </button>
        ))}
      </div>
    </div>
  );
}
export function AbsenceChart({
  people,
  months,
}: {
  people: string[];
  months: Record<string, string | number>[];
}) {
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={months}>
          <CartesianGrid stroke="#edf0e7" />
          <XAxis
            dataKey="period"
            tickFormatter={monthLabel}
            tick={{ fontSize: 10 }}
          />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Legend />
          {people.map((p, i) => (
            <Line
              key={p}
              dataKey={p}
              stroke={colors[i % colors.length]}
              strokeWidth={2}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
