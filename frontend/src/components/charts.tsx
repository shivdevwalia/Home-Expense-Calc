"use client";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
  LineChart,
  Line,
  Legend,
} from "recharts";
import { type ChartPoint, type Slice, rupees, monthLabel } from "@/lib/types";
import {
  Users,
  Car,
  House,
  ShoppingBasket,
  Zap,
  Shapes,
  ChevronRight,
} from "lucide-react";
const colors = [
  "#187663",
  "#e48a50",
  "#8175bf",
  "#4f92bc",
  "#d0a133",
  "#b76379",
];

const categories: Record<string, [typeof Users, string]> = {
  "Household Help": [Users, colors[0]],
  "Home & Living": [House, colors[1]],
  "Food & Groceries": [ShoppingBasket, colors[2]],
  Utilities: [Zap, colors[3]],
  Transport: [Car, colors[4]],
};
export function CategoryIcon({ name }: { name: string }) {
  const [Icon, color] = categories[name] ?? [Shapes, colors[5]];
  return (
    <span
      className="ledger-icon"
      style={{ backgroundColor: color + "1c", color }}
    >
      <Icon size={19} />
    </span>
  );
}
export function SpendingChart({
  points,
  label = "Monthly household expenses",
  onSelect,
}: {
  points: ChartPoint[];
  label?: string;
  onSelect?: (p: string) => void;
}) {
  return (
    <div className="w-full" role="group" aria-label={label}>
      <ResponsiveContainer width="100%" height={216}>
        <BarChart
          data={points.map((x) => ({ ...x, amount: Number(x.amount) }))}
        >
          <CartesianGrid
            vertical={false}
            stroke="#e4eae7"
            strokeDasharray="4 4"
          />
          <XAxis
            dataKey="period"
            tickFormatter={(p) => monthLabel(p).split(" ")[0]}
            tick={{ fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            width={42}
            tick={{ fontSize: 10 }}
            tickFormatter={(v) =>
              Number(v) >= 1000 ? Number(v) / 1000 + "k" : String(v)
            }
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            formatter={(v) => rupees(Number(v))}
            labelFormatter={(p) => monthLabel(String(p))}
          />
          <Bar
            dataKey="amount"
            fill="#a4d4bd"
            maxBarSize={46}
            isAnimationActive={false}
            radius={[5, 5, 0, 0]}
            onClick={(_entry, index) => onSelect?.(points[index].period)}
            cursor={onSelect ? "pointer" : "default"}
          >
            {points.map((p, i) => (
              <Cell
                key={p.period}
                fill={
                  i === points.length - 1 && points.length === 6 && !onSelect
                    ? "#116653"
                    : "#a4d4bd"
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      {!onSelect && (
        <ul className="sr-only">
          {points.map((p) => (
            <li key={p.period}>
              {monthLabel(p.period)}: {rupees(p.amount)}
            </li>
          ))}
        </ul>
      )}
      {onSelect && (
        <div className="grid grid-cols-4 gap-2 sm:grid-cols-6 xl:grid-cols-12">
          {points.map((p) => (
            <button
              className="rounded-lg bg-[#f1f5f3] py-3 text-xs hover:bg-[#daeae3]"
              key={p.period}
              onClick={() => onSelect(p.period)}
            >
              {monthLabel(p.period).split(" ")[0]}
              <strong className="block">{rupees(p.amount)}</strong>
            </button>
          ))}
        </div>
      )}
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
  const rows = items
    .filter((x) => Number(x.amount) > 0)
    .sort((a, b) => Number(b.amount) - Number(a.amount));
  if (!rows.length)
    return <p className="muted py-12">Add an expense to see the breakdown.</p>;
  return (
    <div className="breakdown">
      {rows.map((x, i) => {
        const share =
          Number(total) > 0
            ? (Number(x.amount) * 100) / Number(total)
            : Number(x.share || 0);
        const body = (
          <>
            <span className="flex items-center gap-2">
              {x.name}
              <span className="muted">{share.toFixed(0)}%</span>
              <strong className="ml-auto">{rupees(x.amount)}</strong>
              {onSelect && <ChevronRight size={15} />}
            </span>
            <span className="track">
              <span
                style={{
                  width: Math.min(100, share) + "%",
                  background:
                    categories[x.name]?.[1] ?? colors[i % colors.length],
                }}
              />
            </span>
          </>
        );
        return onSelect ? (
          <button key={x.name} onClick={() => onSelect(x.name)}>
            {body}
          </button>
        ) : (
          <div key={x.name}>{body}</div>
        );
      })}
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
