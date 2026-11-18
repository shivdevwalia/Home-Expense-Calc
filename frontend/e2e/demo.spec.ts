import { test, expect } from "@playwright/test";

test("seeded history, reports, profile dialog and unavailable-provider feedback", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Email address").fill("demo@home-expense.local");
  await page.getByLabel("Password", { exact: true }).fill("HomeDemo!2026");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/dashboard/);
  await page.getByRole("link", { name: "Household Help", exact: true }).click();
  await expect(page.getByText("Sunita Sharma", { exact: true })).toBeVisible();
  await expect(page.getByText("Kavita Patel", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Reports", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Monthly expenses report" }),
  ).toBeVisible();
  const years = page.getByRole("combobox");
  await expect(years.locator("option")).not.toHaveCount(0);
  const firstYear = await years.locator("option").first().textContent();
  await years.selectOption(firstYear!);
  await expect(years).toHaveValue(firstYear!);
  await page.getByRole("button", { name: "Manage profile image" }).click();
  await expect(
    page.getByRole("dialog", { name: "Profile image", exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Choose an image")).toBeVisible();
  await page
    .getByRole("button", { name: "Close profile image dialog" })
    .click();
  await page
    .getByRole("link", { name: "Household Assistant", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Your household assistant" }),
  ).toBeVisible();
  // Check configuration feedback only when no backend key is configured. Never call a provider here.
  const status = await page.request.get("/api/ai/status");
  expect(status.ok()).toBeTruthy();
  if (!(await status.json()).configured) {
    await expect(
      page.getByText(
        "The assistant needs a backend OpenAI key and model configuration.",
      ),
    ).toBeVisible();
  }
});
