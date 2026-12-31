import { test, expect, type Page } from "@playwright/test";

const password = "browser-test-password";
const headings = {
  Dashboard: "A clearer picture of home.",
  "Household Help": "A little help. A lot of care.",
  "Manage Expenses": "Keep your month in order.",
  Reports: "Everything, accounted for.",
  "Household Assistant": "A little help with the details.",
};
const title = (page: Page, section: keyof typeof headings) =>
  page.getByRole("heading", { level: 1, name: headings[section] });
const link = (page: Page, name: keyof typeof headings) =>
  page.getByRole("link", { name, exact: true });

async function signUp(page: Page, name: string) {
  const email = `${name}-${Date.now()}@example.com`;
  await page.goto("/signup");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(title(page, "Dashboard")).toBeVisible();
  return email;
}
/** Another device: writes to the same household without this page knowing. */
async function write(page: Page, path: string, body: object) {
  const session = await (await page.request.get("/api/auth/session")).json();
  const method = path.startsWith("/staff") ? "POST" : "PUT";
  const response = await page.request.fetch(`/api${path}`, {
    method,
    data: body,
    headers: {
      "x-csrf-token": session.csrf,
      origin: new URL(page.url()).origin,
    },
  });
  expect(response.ok()).toBeTruthy();
  return response.json();
}
async function subcategory(page: Page, category: string, name: string) {
  const catalog: {
    name: string;
    subcategories: { id: string; name: string }[];
  }[] = await (await page.request.get("/api/catalog")).json();
  return catalog
    .find((c) => c.name === category)!
    .subcategories.find((s) => s.name === name)!.id;
}
/** Records everything the page ever paints that matches the text, however briefly. */
async function watchFor(page: Page, text: string) {
  await page.evaluate((text) => {
    const seen = window as unknown as { seen: boolean };
    seen.seen = false;
    const look = () => {
      if (document.body.innerText.includes(text)) seen.seen = true;
      requestAnimationFrame(look);
    };
    look();
  }, text);
  return () =>
    page.evaluate(() => (window as unknown as { seen: boolean }).seen);
}

test("sections switch without a reload and each visit starts clean", async ({
  page,
}) => {
  await signUp(page, "switch");
  const role = await subcategory(page, "Household Help", "Cook");
  await write(page, "/staff", {
    name: "Asha QA",
    role_id: role,
    salary: "9000",
  });
  await page.reload();
  await expect(title(page, "Dashboard")).toBeVisible();

  const loaderSeen = await watchFor(page, "Getting your home in order");
  await page.getByText("Asha QA", { exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Asha QA", exact: true }),
  ).toBeVisible();
  await link(page, "Reports").click();
  await expect(title(page, "Reports")).toBeVisible();
  await link(page, "Household Help").click();
  await expect(
    page.getByRole("heading", { name: "Your household team" }),
  ).toBeVisible();

  await link(page, "Manage Expenses").click();
  const category = page.getByRole("combobox", {
    name: "Category",
    exact: true,
  });
  await category.selectOption({ label: "Utilities" });
  await link(page, "Household Assistant").click();
  await expect(title(page, "Household Assistant")).toBeVisible();
  await page.goBack();
  await expect(title(page, "Manage Expenses")).toBeVisible();
  await expect(category).toHaveValue("");
  await page.goForward();
  await expect(title(page, "Household Assistant")).toBeVisible();

  // A switch starts at the top of the new section.
  await page.setViewportSize({ width: 1280, height: 400 });
  await link(page, "Dashboard").click();
  await expect(title(page, "Dashboard")).toBeVisible();
  await page.mouse.move(800, 200);
  await page.mouse.wheel(0, 600);
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(200);
  await page
    .getByRole("link", { name: "Reports", exact: true })
    .evaluate((a: HTMLAnchorElement) => a.click());
  await expect(title(page, "Reports")).toBeVisible();
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(0);
  expect(await loaderSeen()).toBe(false);

  for (const [path, section] of [
    ["/dashboard", "Dashboard"],
    ["/dashboard/overview", "Household Help"],
    ["/dashboard/expenses", "Manage Expenses"],
    ["/dashboard/reports", "Reports"],
    ["/dashboard/chat", "Household Assistant"],
  ] as const) {
    expect((await page.goto(path))?.status()).toBe(200);
    await expect(title(page, section)).toBeVisible();
  }

  const calls: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/")) calls.push(r.url());
  });
  for (const path of ["/dashboard/unknown", "/dashboard/reports/2026"]) {
    expect((await page.goto(path))?.status()).toBe(404);
    await expect(page.getByText("This page could not be found")).toBeVisible();
    await expect(page.getByRole("navigation")).toHaveCount(0);
    await page.waitForLoadState("networkidle");
  }
  expect(calls).toEqual([]);
});

test("a failed refresh keeps the records and warns; a stale edit is refused", async ({
  page,
}) => {
  await signUp(page, "stale");
  const id = await subcategory(page, "Utilities", "Electricity");
  await write(page, `/expenses/${id}`, { amount: "1200" });
  await page.reload();
  await expect(title(page, "Dashboard")).toBeVisible();

  await page.route("**/api/**", (route) => route.abort());
  await link(page, "Manage Expenses").click();
  await expect(title(page, "Manage Expenses")).toBeVisible();
  await expect(page.getByText("may be out of date")).toBeVisible();
  await expect(page.getByRole("button", { name: /Utilities/ })).toContainText(
    "₹1,200",
  );
  await page.unroute("**/api/**");
  const pick = async () => {
    await page
      .getByRole("combobox", {
        name: "Category",
        exact: true,
      })
      .selectOption({ label: "Utilities" });
    await page
      .getByRole("combobox", { name: "Subcategory", exact: true })
      .selectOption({ label: "Electricity" });
  };
  await pick();
  await write(page, `/expenses/${id}`, { amount: "2500", version: 1 });
  await page.getByLabel("Amount (₹)").fill("1300");
  await page.getByRole("button", { name: "Update expense" }).click();
  await expect(
    page.getByText("Record changed. Refresh and review the latest values."),
  ).toBeVisible();

  // Switching away and back is enough to recover.
  await link(page, "Reports").click();
  await expect(title(page, "Reports")).toBeVisible();
  await link(page, "Manage Expenses").click();
  await expect(page.getByRole("button", { name: /Utilities/ })).toContainText(
    "₹2,500",
  );
  await pick();
  await expect(page.getByLabel("Amount (₹)")).toHaveValue("2500.00");
  await page.getByLabel("Amount (₹)").fill("1300");
  await page.getByRole("button", { name: "Update expense" }).click();
  await expect(page.getByText("Saved successfully")).toBeVisible();
});

test("another account never sees the previous one, and an ended session signs out", async ({
  page,
  context,
}) => {
  const first = await signUp(page, "first");
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/$/);
  const firstSeen = await watchFor(page, first);
  await page.getByRole("link", { name: "Create an account" }).click();
  // The sign-in page has the same fields, so wait for the new page before typing.
  await expect(page).toHaveURL(/\/signup$/);
  const second = `second-${Date.now()}@example.com`;
  await page.getByLabel("Email address").fill(second);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(second)).toBeVisible();
  expect(await firstSeen()).toBe(false);

  // The account changes in another tab while this one stays open.
  const other = await context.newPage();
  await other.goto("/dashboard");
  await other.getByRole("button", { name: "Log out" }).click();
  await expect(other).toHaveURL(/\/$/);
  await other.getByLabel("Email address").fill(first);
  await other.getByLabel("Password", { exact: true }).fill(password);
  await other.getByRole("button", { name: "Sign in" }).click();
  await expect(other.getByText(first)).toBeVisible();
  // Any frame that shows the new section together with the old account is a leak.
  await page.evaluate(
    ([account, heading]) => {
      const look = () => {
        const text = document.body.innerText;
        if (text.includes(account) && text.includes(heading))
          sessionStorage.setItem("leaked", "1");
        requestAnimationFrame(look);
      };
      look();
    },
    [second, headings.Reports],
  );
  await link(page, "Reports").click();
  await expect(title(page, "Reports")).toBeVisible();
  await expect(page.getByText(first)).toBeVisible();
  expect(
    await page.evaluate(() => sessionStorage.getItem("leaked")),
  ).toBeNull();

  // The session ends on the server while the browser still holds its cookies.
  await context.addCookies([
    {
      name: "hx_session",
      value: "ended",
      url: new URL(page.url()).origin,
      httpOnly: true,
    },
  ]);
  await link(page, "Household Help").click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
});
