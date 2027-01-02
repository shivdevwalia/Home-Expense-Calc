import React from "react";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Workspace } from "@/components/workspace";
import { WorkspaceShell } from "@/components/workspace-shell";

const nav = vi.hoisted(() => ({
  path: "/dashboard",
  replace: vi.fn(),
  push: vi.fn(),
}));
vi.mock("next/navigation", () => ({
  usePathname: () => nav.path,
  useRouter: () => nav,
}));

type Reply = { status?: number; body: unknown };
let replies: Record<string, () => Reply | Promise<Reply>>;
let requests: { method: string; path: string; body?: string }[];
let electricity: { amount: string; version: number };
const cook = {
  id: "month-1",
  identity: "staff-1",
  name: "Asha",
  role: "Cook",
  salary: "9000.00",
  period: "2026-11-01",
  version: 1,
  calculation: {
    absences: 0,
    deductible_absences: 0,
    deduction: "0",
    advances: "0",
    remaining: "9000",
  },
};
const records = (total: string) => ({
  period: "2026-11-01",
  total,
  average: "0",
  aging: { total: "0", recent: "0", older: "0" },
  trend: [],
  breakdown: [{ name: "Utilities", amount: total, share: "100" }],
  staff: [],
  alerts: [],
});
// The router remounts the page when the section changes and keeps the layout.
const app = () => (
  <WorkspaceShell>
    <Workspace key={nav.path} />
  </WorkspaceShell>
);
let view: ReturnType<typeof render>;
function go(path: string) {
  nav.path = path;
  view.rerender(app());
}
async function open(path = "/dashboard") {
  nav.path = path;
  view = render(app());
  await screen.findByRole("heading", { level: 1 });
  await waitFor(() => expect(sent("/reports/annual?year=2026")).toBe(1));
}
const sent = (path: string) =>
  requests.filter((r) => r.path === path && r.method === "GET").length;
function held(body: () => unknown) {
  let release = () => {};
  const gate = new Promise<void>((resolve) => (release = resolve));
  return {
    release: () => act(async () => release()),
    reply: () => {
      const seen = body();
      return gate.then(() => ({ body: seen }));
    },
  };
}

beforeEach(() => {
  HTMLDialogElement.prototype.close = vi.fn(); // Not implemented by jsdom.
  document.cookie = "hx_csrf=first";
  electricity = { amount: "1200.00", version: 1 };
  requests = [];
  replies = {
    "/auth/session": () => ({
      body: {
        user: { id: "1", email: "first@example.com" },
        household: { id: "1", timezone: "UTC" },
        csrf: "first",
      },
    }),
    "/dashboard": () => ({ body: records(electricity.amount) }),
    "/catalog": () => ({
      body: [
        {
          id: "utilities",
          name: "Utilities",
          subcategories: [{ id: "electricity", name: "Electricity" }],
        },
      ],
    }),
    "/expenses": () => ({
      body: [
        {
          id: "expense-1",
          subcategory_id: "electricity",
          subcategory: "Electricity",
          category: "Utilities",
          ...electricity,
        },
      ],
    }),
    "/staff": () => ({ body: [cook] }),
    "/obligations": () => ({ body: [] }),
    "/reports/years": () => ({ body: [2025, 2026] }),
    "/reports/annual?year=2025": () => ({ body: [] }),
    "/reports/annual?year=2026": () => ({ body: [] }),
  };
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const path = url.replace("/api", ""),
      method = init.method || "GET";
    requests.push({ method, path, body: init.body as string | undefined });
    const reply = replies[method === "GET" ? path : `${method} ${path}`];
    const { status = 200, body } = reply
      ? await reply()
      : { status: 404, body: { detail: "Record not found" } };
    return { ok: status < 400, status, json: async () => body, blob: vi.fn() };
  });
});
afterEach(() => {
  cleanup();
  nav.replace.mockReset();
  nav.push.mockReset();
  vi.unstubAllGlobals();
});

const offline = () => Promise.reject(new TypeError("Failed to fetch"));
const pickElectricity = () => {
  fireEvent.change(screen.getByLabelText("Category"), {
    target: { value: "utilities" },
  });
  fireEvent.change(screen.getByLabelText("Subcategory"), {
    target: { value: "electricity" },
  });
};

describe("switching sections", () => {
  it("shows the new section at once and refreshes the records behind it", async () => {
    await open();
    const refresh = held(() => records("2500.00"));
    replies["/dashboard"] = refresh.reply;
    go("/dashboard/expenses");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Expenses",
    );
    expect(screen.getByText("₹1,200")).toBeInTheDocument();
    await refresh.release();
    expect(await screen.findByText("₹2,500")).toBeInTheDocument();
    expect(sent("/dashboard")).toBe(2);
    expect(sent("/auth/session")).toBe(1);
    expect(sent("/profile/avatar") + sent("/api/profile/avatar")).toBe(1);
  });

  it("does not let a slow refresh overwrite the records loaded after a save", async () => {
    await open();
    const slow = held(() => records(electricity.amount));
    replies["/dashboard"] = slow.reply;
    go("/dashboard/expenses");
    await waitFor(() => expect(sent("/dashboard")).toBe(2));
    replies["/dashboard"] = () => ({ body: records(electricity.amount) });
    replies["PUT /expenses/electricity"] = () => {
      electricity = { amount: "3000.00", version: 2 };
      return { body: {} };
    };
    pickElectricity();
    fireEvent.click(screen.getByRole("button", { name: "Update expense" }));
    await screen.findByText("Saved successfully");
    expect(screen.getByText("₹3,000")).toBeInTheDocument();
    await slow.release();
    expect(screen.getByText("₹3,000")).toBeInTheDocument();
    expect(screen.queryByText("₹1,200")).not.toBeInTheDocument();
  });

  it("ignores the failure of a refresh that a later one has replaced", async () => {
    await open();
    const failing = held(() => ({ detail: "Too late" }));
    replies["/dashboard"] = async () => ({
      ...(await failing.reply()),
      status: 422,
    });
    go("/dashboard/expenses");
    await waitFor(() => expect(sent("/dashboard")).toBe(2));
    replies["/dashboard"] = () => ({ body: records("2500.00") });
    go("/dashboard/reports");
    await waitFor(() => expect(sent("/reports/annual?year=2026")).toBe(2));
    await failing.release();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("keeps the records and says so when the refresh fails, until one succeeds", async () => {
    await open();
    const working = replies["/dashboard"];
    replies["/dashboard"] = offline;
    go("/dashboard/expenses");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "may be out of date",
    );
    expect(screen.getByText("₹1,200")).toBeInTheDocument();
    replies["/dashboard"] = working;
    go("/dashboard/reports");
    await waitFor(() => expect(sent("/reports/annual?year=2026")).toBe(2));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("returns to sign in when the session has expired", async () => {
    await open();
    replies["/dashboard"] = () => ({
      status: 401,
      body: { detail: "Sign in to continue" },
    });
    go("/dashboard/reports");
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/"));
  });

  it("hides the records immediately when the browser is no longer signed in as that user", async () => {
    await open();
    document.cookie = "hx_csrf=; max-age=0";
    go("/dashboard/reports");
    expect(screen.queryByText("first@example.com")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1 })).not.toBeInTheDocument();
    expect(nav.replace).toHaveBeenCalledWith("/");
  });

  it("opens the person clicked on the dashboard, and closes them on leaving", async () => {
    await open();
    fireEvent.click(screen.getByText("Asha"));
    expect(nav.push).toHaveBeenCalledWith("/dashboard/overview");
    go("/dashboard/overview");
    expect(
      await screen.findByRole("heading", { name: "Asha" }),
    ).toBeInTheDocument();
    go("/dashboard/reports");
    go("/dashboard/overview");
    expect(
      screen.getByRole("heading", { name: "Your household team" }),
    ).toBeInTheDocument();
    await waitFor(() => expect(sent("/dashboard")).toBe(4));
  });

  it("starts each visit clean and drops replies meant for the previous section", async () => {
    await open();
    const late = held(() => ({
      items: [{ name: "Electricity", amount: "1200", share: "100" }],
      subtotal: "1200",
    }));
    replies["/reports/details?category=Utilities&period=2026-11"] = late.reply;
    fireEvent.click(screen.getByRole("button", { name: /Utilities/ }));
    go("/dashboard/reports");
    await late.release();
    expect(
      screen.queryByRole("button", { name: "Close category" }),
    ).not.toBeInTheDocument();
    fireEvent.change(screen.getByRole("combobox"), {
      target: { value: "2025" },
    });
    go("/dashboard/expenses");
    pickElectricity();
    go("/dashboard/reports");
    expect(screen.getByRole("combobox")).toHaveValue("2026");
    go("/dashboard/expenses");
    expect(screen.getByLabelText("Category")).toHaveValue("");
    await waitFor(() => expect(sent("/dashboard")).toBe(5));
  });

  it("sends the version its amount came from when records refresh under an open form", async () => {
    await open();
    const refresh = held(() => undefined);
    for (const path of ["/dashboard", "/expenses"]) {
      const fresh = replies[path];
      replies[path] = () => refresh.reply().then(fresh);
    }
    go("/dashboard/expenses");
    pickElectricity();
    electricity = { amount: "2500.00", version: 2 };
    await refresh.release();
    await screen.findByText("₹2,500");
    expect(screen.getByLabelText("Amount (₹)")).toHaveValue(1200);
    replies["PUT /expenses/electricity"] = () => ({
      status: 409,
      body: { detail: "Record changed. Refresh and review the latest values." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update expense" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Record changed. Refresh and review the latest values.",
    );
    const put = () =>
      JSON.parse(requests.filter((r) => r.method === "PUT").at(-1)!.body!);
    expect(put().version).toBe(1);
    // Choosing the item again picks up the latest amount together with its version.
    pickElectricity();
    expect(screen.getByLabelText("Amount (₹)")).toHaveValue(2500);
    replies["PUT /expenses/electricity"] = () => ({ body: {} });
    fireEvent.click(screen.getByRole("button", { name: "Update expense" }));
    await screen.findByText("Saved successfully");
    expect(put().version).toBe(2);
  });
});

it("opens an existing monthly total directly from the ledger", async () => {
  await open("/dashboard/expenses");
  fireEvent.click(screen.getByRole("button", { name: /Utilities/ }));
  fireEvent.click(screen.getByRole("button", { name: "Edit" }));
  expect(screen.getByLabelText("Subcategory")).toHaveValue("electricity");
  expect(screen.getByLabelText("Amount (₹)")).toHaveValue(1200);
  fireEvent.change(screen.getByLabelText("Amount (₹)"), {
    target: { value: "1499.50" },
  });
  expect(
    screen.getByText(/Replacing ₹1,200 with ₹1,499.50/),
  ).toBeInTheDocument();
});
it("only records a bill payment after confirmation", async () => {
  const path = "/obligations/bill/pay";
  replies["/obligations"] = () => ({
    body: [
      {
        id: "bill",
        label: "Electricity",
        amount: "1200",
        period: "2026-11",
        version: 4,
      },
    ],
  });
  replies["POST " + path] = () => ({ body: {} });
  await open("/dashboard/payments");
  fireEvent.click(screen.getByRole("button", { name: "Mark as paid" }));
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(
    requests.filter((r) => r.path === path && r.method === "POST").length,
  ).toBe(0);
  fireEvent.click(screen.getByRole("button", { name: "Mark as paid" }));
  fireEvent.click(screen.getByRole("button", { name: "Confirm payment" }));
  await screen.findByText("Saved successfully");
  expect(
    requests.filter((r) => r.path === path && r.method === "POST").length,
  ).toBe(1);
  expect(JSON.parse(requests.find((r) => r.path === path)!.body!)).toEqual({
    version: 4,
  });
});
