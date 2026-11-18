import { test, expect } from "@playwright/test";

test("attendance previews explain proposed counts/salary and remain readable on mobile", async ({
  page,
}) => {
  // UI-only synthetic fixtures; no user records, paid calls or approvals are submitted.
  const changes: { action: { kind: string }; preview: Record<string, unknown> }[] = [
    {
      action: { kind: "clear_absences" },
      preview: {
        label: "Meera Singh",
        period: "2026-11-01",
        warning: "",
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
      },
    },
    {
      action: { kind: "record_absence" },
      preview: {
        label: "Sunita Sharma",
        day: "2026-11-10",
        warning: "",
        before: {
          absence_count: 3,
          deductible_absences: 2,
          remaining_salary: "6900",
          base_salary: "9000",
          total_advance_deductions: "1500",
          absence_deduction: "600",
        },
        after: {
          absence_count: 4,
          deductible_absences: 2,
          remaining_salary: "6900",
          base_salary: "9000",
          total_advance_deductions: "1500",
          absence_deduction: "600",
          deduct: false,
        },
      },
    },
  ];
  const writes: string[] = [];
  changes.push({
    action: { kind: "add_staff" },
    preview: {
      label: "Melika",
      period: "2026-11-01",
      warning: "",
      before: { active: false },
      after: {
        role: "Housekeeper",
        base_salary: "2",
        remaining_salary: "2",
        unpaid_salary_obligation: "2",
        reuses_history: false,
      },
    },
  });
  await page.route("**/api/**", async (route) => {
    const request = route.request(),
      path = new URL(request.url()).pathname;
    if (request.method() !== "GET") writes.push(path);
    let json: unknown = [];
    if (path === "/api/auth/session")
      json = {
        user: { id: "synthetic", email: "preview@example.com" },
        household: { id: "synthetic", timezone: "America/Toronto" },
        csrf: "synthetic",
      };
    if (path === "/api/dashboard")
      json = {
        period: "2026-11-01",
        total: "0",
        average: "0",
        aging: { total: "0", recent: "0", older: "0" },
        trend: [],
        breakdown: [],
        staff: [],
        alerts: [],
      };
    if (path === "/api/reports/years") json = [2026];
    if (path === "/api/ai/status") json = { configured: true };
    if (path === "/api/ai/conversations")
      json = [{ id: "preview", title: "Synthetic attendance changes" }];
    if (path === "/api/ai/conversations/preview")
      json = {
        messages: [],
        approval: {
          approval: "synthetic",
          digest: "a".repeat(64),
          status: "pending",
          expires_at: "2030-01-01T00:00:00Z",
          changes,
        },
      };
    await route.fulfill({
      status: path === "/api/profile/avatar" ? 404 : 200,
      json,
    });
  });
  await page.goto("/dashboard/chat");
  await expect(
    page.getByText("Proposed changes — not applied yet"),
  ).toBeVisible();
  await expect(
    page.getByText("Remove all absences for November 2026"),
  ).toBeVisible();
  await expect(page.getByText("Add absence on 10 Nov 2026")).toBeVisible();
  await expect(
    page.getByText("No salary deduction for this date."),
  ).toBeVisible();
  const meera = page.getByRole("table", {
    name: "Proposed attendance changes for Meera Singh",
  });
  await expect(
    meera.getByRole("row", { name: "Absences 3 0", exact: true }),
  ).toBeVisible();
  await expect(meera.getByText("₹6,733")).toBeVisible();
  await expect(meera.getByText("₹7,300")).toBeVisible();
  const sunita = page.getByRole("table", {
    name: "Proposed attendance changes for Sunita Sharma",
  });
  await expect(
    sunita.getByRole("row", { name: "Absences 3 4", exact: true }),
  ).toBeVisible();
  await expect(sunita.getByText("unchanged")).toBeVisible();
  await expect(
    page.getByText("Add staff member", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("₹2 / month", { exact: true })).toBeVisible();
  await expect(
    page.getByText("New unpaid salary obligation", { exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "../.cache/approval-preview-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: "../.cache/approval-preview-mobile.png",
    fullPage: true,
  });
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBeTruthy();
  await page.screenshot({
    path: "../.cache/approval-preview-mobile.png",
    fullPage: true,
  });
  expect(writes).toEqual([]);
});
