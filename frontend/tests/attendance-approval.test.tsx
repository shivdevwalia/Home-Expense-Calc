import React from "react";
import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { AttendanceApproval } from "@/components/attendance-approval";

it("explains both people's count and salary transitions using server amounts", () => {
  render(
    <>
      <AttendanceApproval
        kind="clear_absences"
        preview={{
          label: "Meera Singh",
          period: "2026-11-01",
          before: {
            absence_count: 3,
            deductible_absences: 2,
            remaining_salary: "6733",
            base_salary: "8500",
            total_advance_deductions: "1200",
            absence_deduction: "566.67",
          },
          after: {
            absence_count: 0,
            deductible_absences: 0,
            remaining_salary: "7300",
            base_salary: "8500",
            total_advance_deductions: "1200",
            absence_deduction: "0",
            removed_dates: ["2026-11-01", "2026-11-04", "2026-11-05"],
          },
        }}
      />
      <AttendanceApproval
        kind="record_absence"
        preview={{
          label: "Sunita Sharma",
          day: "2026-11-10",
          before: {
            absence_count: 3,
            deductible_absences: 2,
            remaining_salary: "6900",
          },
          after: {
            absence_count: 4,
            deductible_absences: 2,
            remaining_salary: "6900",
            deduct: false,
          },
        }}
      />
    </>,
  );
  expect(
    screen.getByText("Remove all absences for November 2026"),
  ).toBeVisible();
  expect(screen.getByText(/1 Nov 2026.*4 Nov 2026.*5 Nov 2026/)).toBeVisible();
  const meera = within(
    screen.getByRole("table", {
      name: "Proposed attendance changes for Meera Singh",
    }),
  );
  expect(meera.getByText("₹6,733")).toBeVisible();
  expect(meera.getByText("₹7,300")).toBeVisible();
  expect(screen.getByText("Add absence on 10 Nov 2026")).toBeVisible();
  expect(screen.getByText("No salary deduction for this date.")).toBeVisible();
  const sunita = within(
    screen.getByRole("table", {
      name: "Proposed attendance changes for Sunita Sharma",
    }),
  );
  expect(sunita.getByText("4")).toBeVisible();
  expect(sunita.getByText("unchanged")).toBeVisible();
});

it("does not invent a before-salary for an older pending preview", () => {
  render(
    <AttendanceApproval
      kind="clear_absences"
      preview={{
        label: "Legacy",
        period: "2026-11-01",
        before: { saved: { "2026-11-01": true } },
        after: {
          absence_count: 0,
          remaining_salary: "7300",
          removed_dates: ["2026-11-01"],
        },
      }}
    />,
  );
  expect(screen.getByText(/Cancel and request a fresh preview/)).toBeVisible();
  expect(screen.queryByText("unchanged")).not.toBeInTheDocument();
});

it("explains an already-recorded date without implying another absence or deduction", () => {
  render(
    <AttendanceApproval
      kind="record_absence"
      preview={{
        label: "Sunita",
        day: "2026-11-10",
        before: {
          saved: { "2026-11-10": true },
          absence_count: 3,
          deductible_absences: 2,
          remaining_salary: "6900",
        },
        after: {
          absence_count: 3,
          deductible_absences: 2,
          remaining_salary: "6900",
          deduct: true,
        },
      }}
    />,
  );
  expect(
    screen.getByText("Absence already recorded on 10 Nov 2026"),
  ).toBeVisible();
  expect(screen.getByText(/No additional absence will be added/)).toBeVisible();
  expect(
    screen.queryByText("This date will reduce salary."),
  ).not.toBeInTheDocument();
});
