"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Check, MessageCircle, Plus, Send, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AttendanceApproval } from "@/components/attendance-approval";
import { StaffCreationApproval } from "@/components/staff-creation-approval";
import { api, streamApi } from "@/lib/api";
import { rupees } from "@/lib/types";
type Preview = {
  label: string;
  period?: string;
  day?: string;
  date?: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
  warning: string;
};
type Approval = {
  approval: string;
  digest: string;
  expires_at: string;
  status: string;
  changes: { action: { kind: string }; preview: Preview }[];
};
type Message = { id?: string; role: string; content: string };
type Evidence = {
  query: { operation: string };
  result: Record<string, unknown>;
};
type Outcome = { status: string; message?: string };
type Answer = {
  answer: string;
  approval: Approval | null;
  outcome: Outcome | null;
  evidence?: Evidence[];
};
const labels: Record<string, string> = {
  set_expense: "Update expense",
  increment_expense: "Add to monthly expense",
  record_absence: "Record absence",
  remove_absence: "Remove absence",
  clear_absences: "Clear month's absences",
  add_advance: "Record salary advance",
  pay_obligation: "Mark bill paid",
  update_salary: "Update base salary",
  add_staff: "Add staff member",
};
export function ChatWorkspace({
  csrf,
  onChanged,
}: {
  csrf: string;
  onChanged: () => Promise<void>;
}) {
  const [configured, setConfigured] = useState<boolean | null>(null),
    [conversations, setConversations] = useState<
      { id: string; title: string }[]
    >([]),
    [conversation, setConversation] = useState(""),
    [messages, setMessages] = useState<Message[]>([]),
    [approval, setApproval] = useState<Approval | null>(null),
    [input, setInput] = useState(""),
    [busy, setBusy] = useState(false),
    [loading, setLoading] = useState(false),
    [partial, setPartial] = useState(""),
    [error, setError] = useState(""),
    [outcome, setOutcome] = useState<Outcome | null>(null),
    [olderCursor, setOlderCursor] = useState<string | null>(null),
    [evidence, setEvidence] = useState<Evidence[]>([]),
    [retry, setRetry] = useState<{ id: string; content: string } | null>(null);
  const headers = { "x-csrf-token": csrf };
  // Only the history requested last may be shown, whatever order the replies arrive in.
  const requested = useRef(0);
  async function loadHistory(id: string) {
    const ticket = ++requested.current;
    setLoading(true);
    try {
      const h = await api<{
        messages: Message[];
        approval: Approval | null;
        older_cursor?: string | null;
      }>(`/ai/conversations/${id}`);
      if (ticket !== requested.current) return;
      setMessages(h.messages);
      setApproval(h.approval);
      setOlderCursor(h.older_cursor || null);
      setEvidence([]);
    } catch (e) {
      if (ticket === requested.current) throw e;
    } finally {
      if (ticket === requested.current) setLoading(false);
    }
  }
  // An approval card must never outlive the conversation it belongs to.
  function show(id: string) {
    setConversation(id);
    setMessages([]);
    setApproval(null);
    setOlderCursor(null);
    setEvidence([]);
    setOutcome(null);
    setError("");
  }
  async function open(id: string) {
    show(id);
    await loadHistory(id);
  }
  useEffect(() => {
    Promise.all([
      api<{ configured: boolean }>("/ai/status"),
      api<{ id: string; title: string }[]>("/ai/conversations"),
    ])
      .then(([s, rows]) => {
        setConfigured(s.configured);
        setConversations(rows);
        // Unless a conversation was started before this list arrived.
        if (rows.length && !requested.current) return open(rows[0].id);
      })
      .catch((e) => setError(e.message));
  }, []);
  async function create() {
    const item = await api<{ id: string; title: string }>("/ai/conversations", {
      method: "POST",
      headers,
    });
    setConversations((previous) => [item, ...previous]);
    requested.current++;
    setLoading(false);
    show(item.id);
    setRetry(null);
    return item.id;
  }
  async function send(e: FormEvent) {
    e.preventDefault();
    if (!input.trim() || busy || loading || approval) return;
    const content = input,
      request =
        retry?.content === content
          ? retry
          : { id: crypto.randomUUID(), content };
    setBusy(true);
    setError("");
    setOutcome(null);
    setEvidence([]);
    setInput("");
    try {
      const id = conversation || (await create());
      // Shown at once; the server saves it under the same id.
      setMessages((previous) => [
        ...previous.filter((m) => m.id !== request.id),
        { id: request.id, role: "user", content },
      ]);
      setRetry(request);
      const result = await streamApi<Answer>(
        `/ai/conversations/${id}/messages/stream`,
        { headers, body: JSON.stringify({ request_id: request.id, content }) },
        setPartial,
      );
      setMessages((previous) => [
        ...previous,
        {
          id: `answer-${request.id}`,
          role: "assistant",
          content: result.answer,
        },
      ]);
      setApproval(result.approval);
      setOutcome(result.outcome);
      setEvidence(result.evidence || []);
      setRetry(null);
    } catch (e) {
      setMessages((previous) => previous.filter((m) => m.id !== request.id));
      setInput(content);
      setError((e as Error).message);
    } finally {
      setPartial("");
      setBusy(false);
    }
  }
  async function decide(approved: boolean) {
    if (!approval) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<Partial<Answer>>(
        `/ai/approvals/${approval.approval}`,
        {
          method: "POST",
          headers,
          body: JSON.stringify({ digest: approval.digest, approved }),
        },
      );
      // Decided: say so even if the refresh below fails.
      setApproval(result.approval || null);
      setOutcome(result.outcome || null);
      await Promise.all([loadHistory(conversation), onChanged()]);
      setEvidence(result.evidence || []);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function resume() {
    if (!conversation) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<Answer>(
        `/ai/conversations/${conversation}/resume`,
        { method: "POST", headers },
      );
      await loadHistory(conversation);
      setApproval(result.approval);
      setOutcome(result.outcome);
      setEvidence(result.evidence || []);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function loadOlder() {
    if (!olderCursor) return;
    setBusy(true);
    try {
      const result = await api<{
        messages: Message[];
        older_cursor?: string | null;
      }>(`/ai/conversations/${conversation}?before=${olderCursor}`);
      setMessages((previous) => [...result.messages, ...previous]);
      setOlderCursor(result.older_cursor || null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="grid min-w-0 gap-5 xl:grid-cols-[230px_minmax(0,1fr)]">
      <aside className="card max-xl:order-last">
        <Button
          variant="outline"
          className="w-full"
          disabled={busy}
          onClick={() => create().catch((e) => setError(e.message))}
        >
          <Plus size={16} />
          New conversation
        </Button>
        <div className="mt-5 grid gap-2">
          {conversations.map((c, i) => (
            <button
              key={c.id}
              disabled={busy}
              onClick={() => open(c.id).catch((e) => setError(e.message))}
              className={`rounded-lg p-3 text-left text-xs ${conversation === c.id ? "bg-[#eaf0df]" : "hover:bg-[#f5f7ef]"}`}
            >
              {c.title} {conversations.length - i}
            </button>
          ))}
        </div>
        <p className="muted mt-6 text-xs">
          Your conversations and approvals stay private to this household.
        </p>
      </aside>
      <section className="card flex min-h-[650px] min-w-0 flex-col">
        <div className="mb-5 flex items-center gap-3 border-b border-[#e3e7dc] pb-5">
          <span className="rounded-xl bg-[#e5edd8] p-3">
            <MessageCircle size={21} />
          </span>
          <div>
            <h2>Your household assistant</h2>
            <p className="muted text-xs">
              Review each proposed change before it’s saved.
            </p>
          </div>
        </div>
        {configured === false && (
          <p className="mb-4 rounded-lg bg-amber-50 p-4 text-sm">
            The assistant needs a backend OpenAI key and model configuration.
            Your financial data is unchanged.
          </p>
        )}
        {error && (
          <div
            role="alert"
            className="mb-4 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          >
            <p>{error}</p>
            {conversation && (
              <Button
                className="mt-3"
                variant="outline"
                disabled={busy}
                onClick={resume}
              >
                Resume interrupted workflow
              </Button>
            )}
          </div>
        )}
        <div className="flex-1 space-y-5">
          {olderCursor && (
            <Button variant="outline" disabled={busy} onClick={loadOlder}>
              Load older messages
            </Button>
          )}
          {loading && !messages.length && (
            <p role="status" className="muted">
              Opening conversation…
            </p>
          )}
          {!messages.length && !busy && !loading && (
            <div className="py-12 text-center">
              <h2>A little clarity, just ask.</h2>
              <p className="muted mx-auto mt-3 max-w-md">
                Explore spending, attendance, salaries and unpaid bills. Changes
                always come with a preview for your approval.
              </p>
              <div className="mx-auto mt-7 grid max-w-lg gap-3">
                {[
                  "How much did I spend this month?",
                  "Which bills are unpaid?",
                  "Who was absent more than twice this month?",
                ].map((q) => (
                  <Button
                    key={q}
                    variant="outline"
                    className="whitespace-normal text-left"
                    onClick={() => setInput(q)}
                  >
                    {q}
                  </Button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div
              key={m.id || i}
              className={`max-w-[95%] rounded-xl p-4 text-sm leading-relaxed whitespace-pre-wrap ${m.role === "user" ? "ml-auto bg-[#e7efd9]" : "mr-auto bg-[#f5f7f1]"}`}
            >
              <p className="mb-2 text-[10px] font-semibold tracking-wider uppercase text-[#849276]">
                {m.role === "user" ? "You" : "Household assistant"}
              </p>
              {m.content}
            </div>
          ))}
          {partial && (
            <div className="mr-auto max-w-[95%] rounded-xl bg-[#f5f7f1] p-4 text-sm leading-relaxed whitespace-pre-wrap">
              <p className="mb-2 text-[10px] font-semibold tracking-wider uppercase text-[#849276]">
                Household assistant
              </p>
              {partial}
            </div>
          )}
        </div>
        {evidence.length > 0 && (
          <details className="my-5 rounded-lg border border-[#e1e7d7] p-4 text-xs">
            <summary className="cursor-pointer font-semibold">
              Records used for this response
            </summary>
            <p className="muted mt-2 text-xs">
              These are the server-returned snapshots used for this answer, not
              a replacement for reloading current records.
            </p>
            {evidence.map((item, i) => (
              <EvidenceTable key={i} item={item} />
            ))}
          </details>
        )}
        {approval && (
          <section
            className="my-6 rounded-xl border border-[#c9d8ae] bg-[#f7faf0] p-5"
            aria-label="Review proposed financial changes"
          >
            <h2>Review before anything changes</h2>
            <p className="mt-3 inline-flex rounded-full bg-[#e4edda] px-3 py-1 text-sm font-semibold text-[#35513d]">
              Proposed changes — not applied yet
            </p>
            <p className="muted mt-2">
              Expires {new Date(approval.expires_at).toLocaleString()}. Approval
              applies only to the exact changes below.
            </p>
            <div className="my-5 grid gap-4">
              {approval.changes.map((change, i) => (
                <article
                  key={i}
                  className="rounded-lg border border-[#e0e7d5] bg-white p-4"
                >
                  <p className="text-xs font-semibold text-[#789357]">
                    {labels[change.action.kind] || "Review change"}
                  </p>
                  <h3 className="mt-2 font-semibold">{change.preview.label}</h3>
                  {[
                    "clear_absences",
                    "record_absence",
                    "remove_absence",
                  ].includes(change.action.kind) ? (
                    <AttendanceApproval
                      kind={change.action.kind}
                      preview={change.preview}
                    />
                  ) : change.action.kind === "add_staff" ? (
                    <StaffCreationApproval preview={change.preview} />
                  ) : (
                    <>
                      <p className="muted text-xs">
                        {change.preview.day ||
                          change.preview.date ||
                          change.preview.period}
                      </p>
                      <div className="mt-4 grid gap-4 sm:grid-cols-2">
                        <PreviewValues
                          label="Before"
                          values={change.preview.before}
                        />
                        <PreviewValues
                          label="After"
                          values={change.preview.after}
                        />
                      </div>
                      <p className="mt-4 text-xs leading-relaxed text-[#947749]">
                        {change.preview.warning}
                      </p>
                    </>
                  )}
                </article>
              ))}
            </div>
            <div className="flex flex-wrap gap-3">
              <Button disabled={busy} onClick={() => decide(true)}>
                <Check size={16} />
                Approve exact changes
              </Button>
              <Button
                disabled={busy}
                variant="outline"
                onClick={() => decide(false)}
              >
                <X size={16} />
                Cancel changes
              </Button>
            </div>
          </section>
        )}
        {outcome && (
          <p role="status" className="my-4 rounded-lg bg-[#eaf1df] p-4 text-sm">
            {outcome.status === "executed"
              ? "Approved changes completed and verified."
              : outcome.status === "cancelled"
                ? "Cancelled. No financial changes were made."
                : outcome.message || `Review status: ${outcome.status}`}
          </p>
        )}
        {busy && !partial && (
          <p role="status" className="muted my-5">
            Looking up your household and preparing a response…
          </p>
        )}
        <form
          onSubmit={send}
          className="mt-6 flex items-end gap-3 border-t border-[#e3e7dc] pt-5"
        >
          <label className="min-w-0 flex-1">
            Ask about your household
            <textarea
              className="min-h-24 w-full rounded-lg border border-[#dce3d3] bg-white p-3 font-[inherit]"
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              required
              maxLength={4000}
              disabled={busy || Boolean(approval) || configured === false}
              placeholder="Ask a question, compare months, or request a change…"
            />
          </label>
          <Button
            disabled={
              busy ||
              loading ||
              Boolean(approval) ||
              configured === false ||
              !input.trim()
            }
            aria-label="Send message"
          >
            <Send size={18} />
          </Button>
        </form>
        <p className="muted mt-3 text-xs">
          Uses selected household records to answer your request. Financial
          calculations happen on the server; review source amounts before
          approving.
        </p>
      </section>
    </div>
  );
}
function PreviewValues({
  label,
  values,
}: {
  label: string;
  values: Record<string, unknown>;
}) {
  const hidden = new Set([
    "id",
    "version",
    "salary_version",
    "fingerprint",
    "advance_fingerprint",
  ]);
  return (
    <div>
      <p className="mb-2 text-[10px] font-semibold tracking-wider uppercase text-[#8b987f]">
        {label}
      </p>
      {Object.entries(values)
        .filter(([key]) => !hidden.has(key))
        .map(([key, value]) => (
          <p key={key} className="text-xs leading-6">
            <span className="text-[#7d8977]">{key.replaceAll("_", " ")}: </span>
            {key === "saved"
              ? `${Object.keys((value as object) || {}).length} saved absence dates`
              : typeof value === "boolean"
                ? value
                  ? "Yes"
                  : "No"
                : [
                      "amount",
                      "salary",
                      "base_salary",
                      "remaining_salary",
                      "advances",
                      "total_advance_deductions",
                    ].includes(key)
                  ? rupees(String(value))
                  : value === null
                    ? "—"
                    : String(value)}
          </p>
        ))}
    </div>
  );
}

function EvidenceTable({ item }: { item: Evidence }) {
  const result = item.result;
  const source = result.periods || result.records || result.people;
  let rows: Record<string, unknown>[] = [];
  if (Array.isArray(source))
    rows = source
      .filter(
        (x): x is Record<string, unknown> =>
          Boolean(x) && typeof x === "object",
      )
      .map((x) => ({
        ...x,
        ...(x.calculation && typeof x.calculation === "object"
          ? { remaining: (x.calculation as Record<string, unknown>).remaining }
          : {}),
      }));
  else if ("remaining" in result) rows = [result];
  const monetary = new Set([
    "amount",
    "salary",
    "base",
    "remaining",
    "deduction",
    "advances",
    "before",
    "after",
    "change",
  ]);
  const keys = [
    "name",
    "label",
    "subcategory",
    "period",
    "date",
    "paid_at",
    "amount",
    "salary",
    "base",
    "remaining",
    "deduction",
    "advances",
    "absences",
    "deductible_absences",
  ];
  const columns = keys.filter((key) =>
    rows.some((row) => row[key] !== undefined),
  );
  const drivers = Array.isArray(result.category_changes)
    ? (result.category_changes as Record<string, unknown>[])
    : [];
  return (
    <section className="mt-4">
      <h3 className="mb-3 font-semibold capitalize">
        {item.query.operation.replaceAll("_", " ")}
      </h3>
      {rows.length ? (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr>
                {columns.map((c) => (
                  <th className="p-2 text-[#849477] font-normal" key={c}>
                    {c.replaceAll("_", " ")}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i} className="border-t border-[#e8ecdf]">
                  {columns.map((c) => (
                    <td key={c} className="p-2 whitespace-nowrap">
                      {row[c] === undefined
                        ? "—"
                        : monetary.has(c)
                          ? rupees(String(row[c]))
                          : String(row[c])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="muted text-xs">No matching records.</p>
      )}
      {result.total_over_selected_periods !== undefined && (
        <p className="mt-3">
          Total across selected periods:{" "}
          <strong>{rupees(String(result.total_over_selected_periods))}</strong>
        </p>
      )}
      {drivers.length > 0 && (
        <div className="mt-4 grid gap-2">
          {drivers.map((d, i) => (
            <p key={i}>
              {String(d.category)}: {rupees(String(d.before))} →{" "}
              {rupees(String(d.after))}; change {rupees(String(d.change))}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
