import { test, expect } from "@playwright/test";
test("signup, utility replacement, staff attendance/advance, payment and responsive navigation", async ({
  page,
}) => {
  const email = `qa-${Date.now()}@example.com`;
  await page.goto("/signup");
  await page.getByLabel("Email address").fill(email);
  await page
    .getByLabel("Password", { exact: true })
    .fill("browser-test-password");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(page).toHaveURL(/dashboard/);
  await expect(
    page.getByRole("heading", { name: "A clearer picture of home." }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Manage Expenses" }).click();
  await page
    .getByRole("combobox", { name: "Category", exact: true })
    .selectOption({ label: "Utilities" });
  await page
    .getByRole("combobox", { name: "Subcategory", exact: true })
    .selectOption({ label: "Electricity" });
  await page.getByLabel("Amount (₹)").fill("1200");
  await page.getByRole("button", { name: "Add expense", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Saved successfully");
  await page
    .getByRole("combobox", { name: "Category", exact: true })
    .selectOption({ label: "Utilities" });
  await page
    .getByRole("combobox", { name: "Subcategory", exact: true })
    .selectOption({ label: "Electricity" });
  await expect(page.getByLabel("Amount (₹)")).toHaveValue("1200.00");
  await page.getByLabel("Amount (₹)").fill("2500");
  await page
    .getByRole("button", { name: "Update expense", exact: true })
    .click();
  await expect(
    page.getByRole("combobox", { name: "Category", exact: true }),
  ).toHaveValue("");
  await page
    .getByRole("combobox", { name: "Category", exact: true })
    .selectOption({ label: "Household Help" });
  await page
    .getByRole("combobox", { name: "Staff role", exact: true })
    .selectOption({ label: "Cook" });
  await page.getByLabel("Or someone new").fill("Meera QA");
  await page.getByLabel("Monthly base salary (₹)").fill("9000");
  await page
    .getByRole("button", { name: "Add team member", exact: true })
    .click();
  await expect(
    page.getByRole("combobox", { name: "Category", exact: true }),
  ).toHaveValue("");
  await page.getByRole("link", { name: "Household Help", exact: true }).click();
  await page.getByText("Meera QA", { exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Meera QA", exact: true }),
  ).toBeVisible();
  const now = new Date();
  const day = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-01`;
  await page.getByRole("button", { name: day, exact: true }).click();
  await page.getByLabel("Deduct salary for newly added absences").check();
  await page.getByRole("button", { name: "Confirm attendance" }).click();
  await page.getByRole("button", { name: "Add advance", exact: true }).click();
  await page.getByLabel("Amount (₹)").fill("1000");
  await page.getByLabel("Note (optional)").fill("QA travel");
  await page.getByRole("button", { name: "Save advance" }).click();
  await expect(page.getByText("QA travel", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: "Reports", exact: true }).click();
  await page.getByRole("button", { name: "Electricity", exact: false }).click();
  await page.getByRole("button", { name: "Mark as paid", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Electricity", exact: false }),
  ).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "A clearer picture of home." }),
  ).toBeVisible();
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBeTruthy();
});
