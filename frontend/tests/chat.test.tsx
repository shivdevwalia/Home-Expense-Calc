import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ChatWorkspace } from "@/components/chat-workspace";
import { api, streamApi } from "@/lib/api";
vi.mock("@/lib/api", () => ({ api: vi.fn(), streamApi: vi.fn() }));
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
  vi.mocked(streamApi).mockResolvedValue({
    answer: "Review changes",
    approval: proposal,
    outcome: null,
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
    return { messages: [], approval: bulk };
  });
  vi.mocked(streamApi).mockResolvedValue({
    answer: "Review changes",
    approval: bulk,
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

function emptyChat() {
  vi.mocked(api).mockImplementation(async (path, init) => {
    if (path === "/ai/status") return { configured: true };
    if (init?.method === "POST") return { id: "c1", title: "Conversation" };
    return [];
  });
  render(<ChatWorkspace csrf="test" onChanged={async () => {}} />);
}
async function ask(question: string) {
  const box = screen.getByLabelText("Ask about your household");
  await waitFor(() => expect(box).not.toBeDisabled());
  fireEvent.change(box, { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  return box;
}
it("shows the question at once, then text as it arrives, then the final answer", async () => {
  let finish = (_: unknown) => {};
  vi.mocked(streamApi).mockImplementation((_path, _init, onText) => {
    onText("You spent");
    return new Promise((resolve) => (finish = resolve as typeof finish));
  });
  emptyChat();
  const box = await ask("How are we doing?");
  await screen.findByText("You spent");
  expect(screen.getByText("How are we doing?")).toBeVisible();
  expect(box).toHaveValue("");
  const calls = vi.mocked(api).mock.calls.length;
  finish({ answer: "You spent ₹5.", approval: null, outcome: null });
  await screen.findByText("You spent ₹5.");
  expect(screen.queryByText("You spent")).toBeNull();
  // The answer is already here: no second request reloads the conversation.
  expect(vi.mocked(api).mock.calls.length).toBe(calls);
});
it("gives a failed question back and retries it under the same id", async () => {
  vi.mocked(streamApi)
    .mockRejectedValueOnce(new Error("Please try again."))
    .mockResolvedValueOnce({ answer: "Done.", approval: null, outcome: null });
  emptyChat();
  const box = await ask("What is due?");
  await screen.findByRole("alert");
  expect(box).toHaveValue("What is due?");
  await ask("What is due?");
  await screen.findByText("Done.");
  const ids = vi
    .mocked(streamApi)
    .mock.calls.map(([, init]) => JSON.parse(init.body as string).request_id);
  expect(ids[0]).toBe(ids[1]);
});

function twoChats() {
  const replies: Record<string, { resolve: Function; reject: Function }> = {};
  vi.mocked(api).mockImplementation((path) => {
    if (path === "/ai/status") return Promise.resolve({ configured: true });
    if (path === "/ai/conversations")
      return Promise.resolve([
        { id: "a", title: "Chat" },
        { id: "b", title: "Chat" },
      ]);
    return new Promise((resolve, reject) => {
      replies[path.split("/").pop()!] = { resolve, reject };
    });
  });
  render(<ChatWorkspace csrf="test" onChanged={async () => {}} />);
  return replies;
}
const card = () =>
  screen.queryByRole("region", { name: "Review proposed financial changes" });
it("never shows a slow conversation's approval under the one opened after it", async () => {
  const replies = twoChats();
  fireEvent.click(await screen.findByRole("button", { name: "Chat 1" }));
  await waitFor(() => expect(replies.b).toBeDefined());
  replies.b.resolve({
    messages: [{ role: "user", content: "Question in B" }],
    approval: null,
  });
  await screen.findByText("Question in B");
  replies.a.resolve({
    messages: [{ role: "user", content: "Question in A" }],
    approval: proposal,
  });
  await new Promise((done) => setTimeout(done));
  expect(card()).toBeNull();
  expect(screen.queryByText("Question in A")).toBeNull();
  expect(screen.getByText("Question in B")).toBeVisible();
});
it("removes the approval card at once on leaving its conversation, even if the next fails", async () => {
  const replies = twoChats();
  await waitFor(() => expect(replies.a).toBeDefined());
  replies.a.resolve({ messages: [], approval: proposal });
  await waitFor(() => expect(card()).not.toBeNull());
  fireEvent.click(screen.getByRole("button", { name: "Chat 1" }));
  expect(card()).toBeNull();
  replies.b.reject(new Error("Could not load."));
  await screen.findByText("Could not load.");
  expect(card()).toBeNull();
});
it("reports an approved change as done even when reloading the chat fails", async () => {
  let decided = false;
  vi.mocked(api).mockImplementation(async (path) => {
    if (path === "/ai/status") return { configured: true };
    if (path === "/ai/conversations") return [{ id: "a", title: "Chat" }];
    if (path.startsWith("/ai/approvals/")) {
      decided = true;
      return { approval: null, outcome: { status: "executed" } };
    }
    if (decided) throw new Error("Offline");
    return { messages: [], approval: proposal };
  });
  const changed = vi.fn().mockResolvedValue(undefined);
  render(<ChatWorkspace csrf="test" onChanged={changed} />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Approve exact changes" }),
  );
  await screen.findByText("Offline");
  expect(
    screen.getByText("Approved changes completed and verified."),
  ).toBeVisible();
  expect(card()).toBeNull();
  expect(changed).toHaveBeenCalledTimes(1);
});

it("isolates drafts and failed request IDs when switching conversations", async () => {
  const replies = twoChats();
  const empty = { messages: [], approval: null };
  await waitFor(() => expect(replies.a).toBeDefined());
  replies.a.resolve(empty);
  vi.mocked(streamApi).mockRejectedValue(new Error("Offline"));
  const box = await ask("What is due?");
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Chat 1" }));
  expect(box).toHaveValue("");
  expect(box).toBeDisabled();
  replies.b.resolve(empty);
  await ask("What is due?");
  await screen.findByRole("alert");
  fireEvent.change(box, { target: { value: "A different draft" } });
  fireEvent.click(screen.getByRole("button", { name: "Chat 2" }));
  expect(box).toHaveValue("What is due?");
  replies.a.resolve(empty);
  await ask("What is due?");
  await screen.findByRole("alert");
  const ids = vi
    .mocked(streamApi)
    .mock.calls.map(([, init]) => JSON.parse(init.body as string).request_id);
  expect(ids[0]).toBe(ids[2]);
  expect(ids[0]).not.toBe(ids[1]);
  fireEvent.click(screen.getByRole("button", { name: "Chat 1" }));
  expect(box).toHaveValue("A different draft");
});

it("keeps sending disabled until a failed history load is retried and checked for approval", async () => {
  const replies = twoChats();
  await waitFor(() => expect(replies.a).toBeDefined());
  replies.a.reject(new Error("Unavailable"));
  const retry = await screen.findByRole("button", {
    name: "Retry conversation",
  });
  const box = screen.getByLabelText("Ask about your household");
  expect(box).toBeDisabled();
  fireEvent.click(retry);
  replies.a.resolve({ messages: [], approval: proposal });
  await waitFor(() => expect(card()).not.toBeNull());
  expect(box).toBeDisabled();
  expect(vi.mocked(streamApi)).not.toHaveBeenCalled();
});
