import React from "react";
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { StaffCreationApproval } from "@/components/staff-creation-approval";

it("shows the exact small monthly salary and unpaid obligation without implying payment", () => {
  render(
    <StaffCreationApproval
      preview={{
        label: "Melika",
        period: "2026-11-01",
        before: { active: false },
        after: {
          role: "Housekeeper",
          base_salary: "2",
          remaining_salary: "2",
          unpaid_salary_obligation: "2",
          reuses_history: false,
        },
      }}
    />,
  );
  expect(
    screen.getByText("Add Melika as Housekeeper for Nov 2026."),
  ).toBeVisible();
  expect(screen.getByText("₹2 / month")).toBeVisible();
  expect(screen.getByText("New unpaid salary obligation")).toBeVisible();
  expect(screen.getByText(/It does not send a payment/)).toBeVisible();
  expect(screen.getByText(/Added only after approval/)).toBeVisible();
});
