export type Category = {
  id: string;
  name: string;
  subcategories: { id: string; name: string }[];
};
export type Expense = {
  id: string;
  subcategory_id: string;
  category: string;
  subcategory: string;
  amount: string;
  period: string;
  version: number;
};
export type Person = {
  id: string;
  identity: string;
  name: string;
  role: string;
  salary: string;
  period: string;
  version: number;
  calculation: {
    base: string;
    days: number;
    absences: number;
    deductible_absences: number;
    advances: string;
    deduction: string;
    remaining: string;
  };
};
export type Obligation = {
  id: string;
  label: string;
  amount: string;
  period: string;
  version: number;
  paid_at: string | null;
};
export type ChartPoint = { period: string; amount: string };
export type Slice = { name: string; amount: string; share?: string };
export type Dashboard = {
  period: string;
  total: string;
  average: string;
  aging: { total: string; recent: string; older: string };
  trend: ChartPoint[];
  breakdown: Slice[];
  staff: Person[];
  alerts: { id: string; text: string }[];
};
export type Report = {
  period: string;
  total: string;
  categories: Slice[];
  expenses: Expense[];
  staff: Person[];
};
export type Advance = {
  id: string;
  amount: string;
  note: string;
  date: string;
  version: number;
};
// Building an Intl formatter is slow, so each one is built once and reused.
const rupeeFormat = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  // Paise are shown unless they are zero: people approve and pay these exact amounts.
  trailingZeroDisplay: "stripIfInteger",
});
// Parsed and formatted in UTC so a device changing timezone can't shift the month.
const monthFormat = new Intl.DateTimeFormat("en-IN", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
export const rupees = (value: string | number) =>
  rupeeFormat.format(Number(value));
export const monthLabel = (period: string) => {
  const date = new Date(period.slice(0, 7) + "-01T12:00:00Z");
  // format() throws on an invalid date.
  return isNaN(date.getTime()) ? "Invalid Date" : monthFormat.format(date);
};
