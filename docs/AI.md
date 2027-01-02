# LangGraph assistant

## Trust boundary

The model can call only two structured tools: `read_household` (closed operation enum for scoped expenses/staff/salary/advances/unpaid/payments/period comparisons) and `prepare_changes` (strict discriminated Pydantic financial actions). Neither accepts a user ID, household ID, SQL, Python, shell command or external URL. Backend authentication supplies a fixed `HouseholdService`; all lookups include household scope and use the same financial services as normal UI requests.

The graph loops assistant -> tools -> assistant for reads and branches tools -> approval interrupt for changes. Conversation messages and PostgreSQL checkpoints persist across requests. User-facing message history is separate from the graph checkpoint state. Retrieved notes/names are untrusted data. Prompt rules instruct the model to clarify ambiguity and use deterministic calculations; strict schemas, scope, approval/version revalidation and transaction boundaries enforce write safety independently of model obedience. Prompt instructions alone cannot guarantee that all natural-language explanations are accurate.

Follow-ups with prior tool results force a new `read_household` call before an answer; a model that ignores that requirement receives a safe503 instead of exposing an unverified stale response. Older conversation results remain historical snapshots. Staff queries expose `absences_more_than` as an exclusive threshold: `2` means three or more recorded days, including non-deductible days. The old `minimum_absences` spelling remains accepted for checkpoint compatibility but is not advertised to the model.

## Human review

New staff creation uses `add_staff(name, role, salary)` through the same `staff_creation_context` validation and `add_staff` domain service as the normal form. Available role names come from scoped staff/catalog reads; no existing staff ID is required for a new person. A complete request prepares an approval card directly, without conversational yes/no loops. The card shows exact monthly INR pay, calculated remaining salary and the unpaid salary obligation. Chat confirmation never executes the creation.

Creation previews bind current-month/name/role state and any reused identity's attendance/advance snapshots. Duplicate active names are rejected with the same case/whitespace rules as the form. Approval creates staff/monthly salary/obligation atomically, retains existing history when applicable, and records a replay-safe receipt. It does not send payment or copy future months. Small explicit amounts such as ₹2 remain ₹2; the card lets the user review the amount rather than silently treating it as ₹2,000.

Preview contains affected name/item, accounting date, before/after amounts or attendance, expected versions, warnings, and salary impacts. The API stores canonical JSON and its SHA-256 digest, user/household/conversation scope, status and 30-minute expiry. The browser submits only approval ID, digest and decision. Changing the digest or using another household is rejected. Chat text cannot authorize financial writes.

`clear_absences` reviews all currently saved dates for one staff identity and one explicit first-of-month period as a single action. Staff reads include saved date/deduction flags so attendance requests can be planned without guessing dates. The preview lists exact removal dates and final salary effects; approval rechecks the saved calendar and advance/salary versions before using the ordinary attendance service. Other months are untouched. Clear+add for different people is one atomic approved action set; cancel, stale snapshots, rollback and receipt replay are tested. Tool/action limits are unchanged.

Staff reads also expose short `staff_ref` references. The model-facing `ToolChangeSet` accepts these or valid legacy UUIDs; the backend resolves exact references using only the authenticated household's staff, then validates the normal UUID-only `ChangeSet`. Approvals/digests/receipts keep canonical UUIDs. References are not authentication tokens and never replace ownership checks. Unknown/colliding references are rejected rather than guessed. Tool validation feedback lists field paths/messages without rejected input values, so a model can correct an invalid ID instead of retrying an opaque failure until the budget expires.

Attendance approval cards show a plain-language action/date, exact dates to remove, Current versus After approval absence counts/deductible days/remaining salary, explicit non-deductible wording and an unchanged-salary label. An optional salary breakdown shows base salary, absence deductions and all-time advances. A prominent proposed/not-applied badge separates preview from saved data. These amounts and counts come from the backend's shared calculation service, not frontend arithmetic.

New approval snapshots carry `preview_version=2` with bound before/after comparison values. Older pending approvals retain their stored digest and original revalidation shape; display-only comparisons may be derived from their bound snapshots without reading current balances as historical facts or modifying the record. Incomplete or inconsistent snapshots get an explicit older-preview message. Both unchanged legacy execution and stale legacy rejection are tested. The desktop/mobile browser preview test uses synthetic intercepted UI data; PostgreSQL tests independently verify the calculations and digest compatibility. No model calls are required for this presentation change.

Execution obtains household/approval locks, revalidates the exact preview and versions, executes approved operations transactionally, stores a unique receipt and audits the action. Receipt commit occurs before graph completion, making checkpoint replay safe. Cancellation/expiry/staleness does not perform the proposed financial writes. Proposal creation is idempotent by the server's chat request ID so retrying a tool node does not create replacement proposals. Conversation advisory locks serialize writers across backend workers; use direct PostgreSQL connections, not transaction-pooled connections for session advisory locks.

Operational conversation/checkpoint/approval/audit metadata is saved without a separate financial approval; no expense, salary, absence, advance or payment is changed until the approval control is used. Compound-action previews and failure scenarios need continued regression coverage; see `PROGRESS.md` for exact tested scope.

## Response time

- **Connections.** `localhost` in `DATABASE_URL` becomes `127.0.0.1`: on Windows it resolves to IPv6 first, which Docker does not publish, and each new connection waited out the 5 s timeout. The conversation lock and the checkpointer share one pooled connection. The provider connection is kept for 240 s and opened when the chat page loads (an unauthenticated request without data).
- **Reads before the first model call.** `app/agents/fast_reads.py` recognizes the records a question needs and the server reads them first, which saves a model round trip. When unsure (unresolved period, follow-up that refers back) it reads nothing and the ordinary workflow, including the forced fresh read, applies. The model keeps its tools either way.
- **Answers without a model.** Exactly worded questions for a month's total, unpaid bills, or absences above a count are answered from the same read with a fixed sentence. Anything else in the question sends it to the model.
- **Streaming.** Newline-separated JSON events: `text` pieces, then one `done` (the authoritative result) or `error`. Errors before the first text keep their HTTP status. A forced fresh read is never streamed before it is verified. If the browser disconnects, the answer is still finished and saved.

## Bounds and privacy

History returns the latest 100 persisted messages with an older-page cursor; the UI can load earlier pages. Provider context is separately limited to the latest20 messages and a24,000-character budget. Evidence tables display server-returned record snapshots, totals and comparison drivers. Compound previews compute the combined final salary consequences before approval. A malformed approval digest is rejected before checkpoint resumption; failed turns can resume without duplicating user messages or approved writes.

Defaults: 8 model/tool steps, max8 proposed actions, at most12 compared periods, max100 read records per result, last20 messages for model context, max1500 output tokens per model turn, max20s provider call,45s checked workflow deadline, recursion limit24,20 AI requests/user/15min. Limits are not a guaranteed currency-denominated spend cap. The workflow checks its deadline between steps; an in-flight provider call can finish after that boundary. The UI streams text through `/messages/stream`; `/messages` still returns one JSON result.

No arbitrary tool execution, external browsing, RAG or vector database is added. LangSmith tracing is disabled during graph API runs. Access logs are disabled in documented server commands; exception logging records only a request ID/type, not SQL values, tokens or prompts. OpenAI key stays in backend settings as SecretStr. No live model call is made by standard tests. Read outputs are bounded, but report/service query counts still need performance review for large households.

## Setup

Key configuration status reports presence only. A provider authentication rejection produces sanitized HTTP503 feedback; update the private key, restart, then resume. The corrected credential has now passed sampled live checks. See [LIVE-AI-VERIFICATION.md](LIVE-AI-VERIFICATION.md) for actual results, fixes, costs and opt-in synthetic-only rerun instructions. Do not treat mocked workflow tests as proof of live-model accuracy or sampled live checks as guarantees for all future answers.

Initialize the official saver schema once after migrations:

```powershell
python -m app.agents.checkpoints
```

It creates official checkpoint tables in dedicated `v3_agent`, not in financial tables. This command is explicit; API handlers do not create schema. Supply private `OPENAI_API_KEY` and optional `OPENAI_MODEL` (default `gpt-4.1-mini`), then restart FastAPI. The assistant's configuration status exposes only a boolean and model name, never the key. If the key is missing, financial UI remains usable and chat is disabled with a configuration message.

Deterministic tests inject a queued fake model while using real PostgreSQL business services and the real saver for resumption tests. This verifies routing, persistence and approval mechanics, not real LLM interpretation reliability. Live tests require a configured private key and an explicit cost-conscious testing decision.

Attendance proposals can include distinct dates for the same person/month in one prepare_changes call, up to the existing eight-action bound. Duplicate/opposing same-date edits and month-clear/day-edit overlap are rejected. Full-set salary consequences are previewed before approval. Locked revalidation precedes atomic execution; successive day changes retain earlier edits from that approved transaction.
