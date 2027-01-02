import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { StaffDetails } from "@/components/staff-details";
import type { ChartPoint, Person } from "@/lib/types";

const draws = vi.hoisted(() => vi.fn());
const api = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => ({ api }));
vi.mock("@/components/charts", async (original) => {
  const { SpendingChart } =
    await original<typeof import("@/components/charts")>();
  return {
    SpendingChart: (props: { points: ChartPoint[] }) => {
      draws();
      return <SpendingChart {...props} />;
    },
  };
});

const staff = (identity: string, name: string): Person => ({
  id: `month-${identity}`,
  identity,
  name,
  role: "Cook",
  salary: "8500",
  period: "2026-11-01",
  version: 1,
  calculation: {
    base: "8500",
    days: 30,
    absences: 0,
    deductible_absences: 0,
    advances: "0",
    deduction: "0",
    remaining: "8500",
  },
});
const meera = staff("meera", "Meera Singh");
const row = (period: string, salary: string) => ({
  period,
  salary,
  amount: salary,
  active: true,
});
let history: Record<string, ReturnType<typeof row>[]>;
const details = (person: Person) => (
  <StaffDetails
    person={person}
    csrf="token"
    onBack={() => {}}
    onSaved={async () => {}}
  />
);
const bar = (name: string) =>
  screen.findByRole("button", { name, hidden: true });

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  history = {
    meera: [row("2025-10-01", "7000"), row("2026-11-01", "8500")],
    asha: [row("2026-11-01", "9100")],
  };
  api.mockReset().mockImplementation(async (path: string) => {
    if (path.endsWith("/history")) return history[path.split("/")[2]];
    return path.includes("/attendance") ? {} : [];
  });
});

it("does not redraw the salary chart while typing an advance or tapping days", async () => {
  render(details(meera));
  await bar("Nov 2026: ₹8,500");
  draws.mockClear();
  fireEvent.click(screen.getByRole("button", { name: "Add advance" }));
  const note = screen.getByLabelText("Note (optional)");
  for (const value of ["f", "fe", "fee"])
    fireEvent.change(note, { target: { value } });
  fireEvent.change(screen.getByLabelText("Amount (₹)"), {
    target: { value: "250" },
  });
  expect(note).toHaveValue("fee");
  const day = screen.getByRole("button", { name: "2026-11-10" });
  fireEvent.click(day);
  expect(day).toHaveAttribute("aria-pressed", "true");
  expect(draws).not.toHaveBeenCalled();
});

it("updates the salary chart for another year, person or saved salary", async () => {
  const view = render(details(meera));
  await bar("Nov 2026: ₹8,500");
  expect(
    screen.getByRole("img", { name: "Monthly household expenses" }),
  ).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Salary history year"), {
    target: { value: "2025" },
  });
  await bar("Oct 2025: ₹7,000");
  await bar("Nov 2025: ₹0");
  view.rerender(details(staff("asha", "Asha Rao")));
  await bar("Nov 2026: ₹9,100");
  // Salaries are edited on the expenses page, so the details reopen afterwards.
  view.unmount();
  history.asha = [row("2026-11-01", "9900")];
  render(details(staff("asha", "Asha Rao")));
  await bar("Nov 2026: ₹9,900");
});

it("does not invite a second advance when only the refresh after saving fails", async () => {
  const onSaved = vi.fn().mockRejectedValue(new Error("Offline"));
  render(
    <StaffDetails
      person={meera}
      csrf="token"
      onBack={() => {}}
      onSaved={onSaved}
    />,
  );
  await bar("Nov 2026: ₹8,500");
  fireEvent.click(screen.getByRole("button", { name: "Add advance" }));
  fireEvent.change(screen.getByLabelText("Amount (₹)"), {
    target: { value: "1000" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save advance" }));
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Your change was saved.",
  );
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: "Save advance" })).toBeNull(),
  );
  expect(screen.queryByRole("alert")).toBeNull();
  const posts = api.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts).toHaveLength(1);
});

it("keeps the form open when the advance itself was not saved", async () => {
  render(details(meera));
  await bar("Nov 2026: ₹8,500");
  fireEvent.click(screen.getByRole("button", { name: "Add advance" }));
  fireEvent.change(screen.getByLabelText("Amount (₹)"), {
    target: { value: "1000" },
  });
  api.mockRejectedValueOnce(new Error("Server unavailable."));
  fireEvent.click(screen.getByRole("button", { name: "Save advance" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Server unavailable.",
  );
  expect(screen.getByLabelText("Amount (₹)")).toHaveValue(1000);
});
