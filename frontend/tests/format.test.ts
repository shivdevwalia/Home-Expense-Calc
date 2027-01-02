import { afterEach, expect, it, vi } from "vitest";
import { monthLabel, rupees } from "@/lib/types";

const freshRupees = (value: string | number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    trailingZeroDisplay: "stripIfInteger",
  }).format(Number(value));
const oldMonthLabel = (period: string) =>
  new Date(period.slice(0, 7) + "-01T12:00:00").toLocaleDateString("en-IN", {
    month: "short",
    year: "numeric",
  });

afterEach(() => vi.unstubAllEnvs());

it("formats rupees exactly as a new formatter would", () => {
  const values = [
    0,
    -0,
    0.4,
    0.5,
    1,
    1.5,
    2.5,
    999.99,
    1000,
    99999.5,
    100000,
    12345678,
    1000000000,
    1e15,
    1e21,
    Number.MAX_SAFE_INTEGER,
    Number.MAX_VALUE,
    -1,
    -8500.75,
    NaN,
    Infinity,
    -Infinity,
    "0",
    "0.00",
    "8500",
    "8500.50",
    "566.67",
    "1000000000.00",
    "99999999999999999999",
    "-1200",
    "",
    " 12 ",
    "1e3",
    "1,000",
    "abc",
    "null",
  ];
  for (let i = 0; i < 500; i++) values.push(i * 7919.37, String(i * 101.25));
  for (const value of values) expect(rupees(value)).toBe(freshRupees(value));
  expect(rupees("1234567.4")).toBe("₹12,34,567.40");
  expect(rupees("abc")).toBe("₹NaN");
  for (const value of [undefined, null] as unknown as string[])
    expect(rupees(value)).toBe(freshRupees(value));
});

it("never hides paise, and leaves whole amounts short", () => {
  expect(rupees("999.60")).toBe("₹999.60");
  expect(rupees("0.40")).toBe("₹0.40");
  expect(rupees("100.01")).not.toBe(rupees("100.49"));
  expect(rupees("1000.00")).toBe("₹1,000");
});

it.each([
  ["UTC", 0],
  ["Asia/Kolkata", -330],
  ["America/Los_Angeles", 480],
  ["Pacific/Kiritimati", -840],
])("labels months exactly as a new formatter would in %s", (zone, offset) => {
  vi.stubEnv("TZ", zone);
  expect(new Date(2026, 0, 1).getTimezoneOffset()).toBe(offset);
  for (let year = 1990; year <= 2040; year++)
    for (let month = 1; month <= 12; month++) {
      const period = `${year}-${String(month).padStart(2, "0")}`;
      for (const input of [period, `${period}-01`, `${period}-31T23:59:59Z`])
        expect(monthLabel(input)).toBe(oldMonthLabel(input));
    }
  for (const input of ["", "abc", "2026", "2026-13", "2026-00", "undefined"])
    expect(monthLabel(input)).toBe(oldMonthLabel(input));
  expect(monthLabel("2026-11-01")).toBe("Nov 2026");
  expect(monthLabel("2026-13")).toBe("Invalid Date");
});
