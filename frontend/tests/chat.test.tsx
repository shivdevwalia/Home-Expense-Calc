import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ChatWorkspace } from "@/components/chat-workspace";
import { api } from "@/lib/api";
vi.mock("@/lib/api", () => ({ api: vi.fn() }));
afterEach(() => vi.resetAllMocks());
const proposal = {
  approval: "approval-1",
  digest: "a".repeat(64),
  expires_at: "2030-01-01T12:00:00Z",
  status: "pending",
  changes: [
    {
      action: { kind: "set_expense" },
      preview: {
        label: "Electricity",
        period: "2026-11-01",
        before: { amount: "1200.00", version: 1 },
        after: { amount: "3500.00" },
        warning: "Original obligation remains unchanged.",
      },
    },
  ],
};
it("requires a separate exact approval control and submits no replacement actions", async () => {
  let reviewed = false;
  vi.mocked(api).mockImplementation(async (path, init) => {
    if (path === "/ai/status") return { configured: true };
    if (path === "/ai/conversations" && init?.method === "POST")
      return { id: "conversation-1" };
    if (path === "/ai/conversations") return [];
    if (path.endsWith("/messages"))
      return { answer: "Review changes", approval: proposal, outcome: null };
    if (path === "/ai/approvals/approval-1") {
      reviewed = true;
      return { approval: null, outcome: { status: "executed" } };
    }
    return {
      messages: [
        { role: "user", content: "Update electricity to 3500" },
        { role: "assistant", content: "Review the exact changes below." },
      ],
      approval: reviewed ? null : proposal,
    };
  });
  const changed = vi.fn().mockResolvedValue(undefined);
  render(<ChatWorkspace csrf="test-csrf" onChanged={changed} />);
  await waitFor(() =>
    expect(
      screen.getByLabelText("Ask about your household"),
    ).not.toBeDisabled(),
  );
  fireEvent.change(screen.getByLabelText("Ask about your household"), {
    target: { value: "Update electricity to 3500" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByRole("region", {
    name: "Review proposed financial changes",
  });
  expect(
    vi
      .mocked(api)
      .mock.calls.some(([path]) => path.startsWith("/ai/approvals/")),
  ).toBe(false);
  fireEvent.click(
    screen.getByRole("button", { name: "Approve exact changes" }),
  );
  await screen.findByText("Approved changes completed and verified.");
  const call = vi
    .mocked(api)
    .mock.calls.find(([path]) => path === "/ai/approvals/approval-1");
  expect(JSON.parse(call?.[1]?.body as string)).toEqual({
    digest: "a".repeat(64),
    approved: true,
  });
  expect(changed).toHaveBeenCalledTimes(1);
});
it("disables live chat when backend configuration is missing", async () => {
  vi.mocked(api).mockImplementation(async (path) =>
    path === "/ai/status" ? { configured: false } : [],
  );
  render(<ChatWorkspace csrf="test" onChanged={async () => {}} />);
  await screen.findByText(/needs a backend OpenAI key/);
  expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
});

it("shows the exact removal dates for a month clear without submitting approval", async () => {
  const bulk = {
    ...proposal,
    changes: [
      {
        action: { kind: "clear_absences" },
        preview: {
          label: "Meera Singh",
          period: "2026-11-01",
          before: { saved: { "2026-11-02": true, "2026-11-04": false } },
          after: {
            removed_dates: ["2026-11-02", "2026-11-04"],
            absence_count: 0,
            remaining_salary: "7300",
          },
          warning: "Other months remain unchanged.",
        },
      },
    ],
  };
  vi.mocked(api).mockImplementation(async (path, init) => {
    if (path === "/ai/status") return { configured: true };
    if (path === "/ai/conversations" && init?.method === "POST")
      return { id: "bulk-chat" };
    if (path === "/ai/conversations") return [];
    if (path.endsWith("/messages"))
      return { answer: "Review changes", approval: bulk };
    return { messages: [], approval: bulk };
  });
  render(<ChatWorkspace csrf="test" onChanged={async () => {}} />);
  await waitFor(() =>
    expect(
      screen.getByLabelText("Ask about your household"),
    ).not.toBeDisabled(),
  );
  fireEvent.change(screen.getByLabelText("Ask about your household"), {
    target: { value: "Clear Meera's absences this month" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByText("Clear month's absences");
  expect(
    screen.getByText(/Dates to remove: 2 Nov 2026.*4 Nov 2026/),
  ).toBeVisible();
  expect(screen.getByText("Proposed changes — not applied yet")).toBeVisible();
  expect(
    vi
      .mocked(api)
      .mock.calls.some(([path]) => path.startsWith("/ai/approvals/")),
  ).toBe(false);
});
