# Live AI verification — 8 November 2026

Backend key recognition: **configured=true**, model `gpt-4.1-mini`. The user-requested retry successfully authenticated against the real OpenAI API. Key contents were never displayed. No shell key/base-URL override was present.

Live LangGraph invocations ran through authenticated FastAPI routes with the real OpenAI client. They used only generated demo households in random disposable PostgreSQL test schemas, including their own checkpoint tables and an extra synthetic Sunita for ambiguity testing. The source and application databases, V2, and production were not modified or imported. Generated test schemas were cleaned up by the existing isolated-test fixture.

## Results

| Scenario | Live result |
| --- | --- |
| Read-only spending and monthly comparison/explanation | Passed targeted rerun: exact salary-inclusive total, correct currency, exact subcategory amounts and backend difference; no financial writes |
| Contextual follow-up | Passed: fresh record evidence and correct higher month/amounts |
| Single action, pending history/resume, cancellation | Passed: pending proposal reload/retry/resume bound to original ID; cancellation left financial snapshot unchanged; zero additional model calls |
| Approved single action and exactly-once replay | Passed: increment applied once, repeated approval returned receipt without another mutation |
| Compound approval and exactly-once replay | Passed targeted rerun: expense increment, deductible absence and advance executed in one three-action receipt, after approval only; replay unchanged |
| Conditional payment and already-paid no-op | Passed: unpaid bill proposed/approved/paid once; follow-up recognized paid state without another proposal |
| Ambiguous-name clarification | Passed: asked which Sunita, no proposal or financial write |

These results combine the initial accepted run and targeted reruns, not one final all-scenario run. The original first attempt before credential correction returned HTTP401 and stopped. In the accepted run, read validation and compound preparation initially failed; they were investigated and only affected cases rerun. A later review rejected an insufficiently strict read assertion because the model mixed parent/subcategory totals. The final stricter check and manual answer review passed. Earlier failed/diagnostic responses are not counted as successes.

Observed successful-provider retry usage, including diagnosis and test-harness failures: **38 model invocations**, **67,588 input tokens** (27,264 cached), **1,778 output tokens**, estimated **$0.0217008 USD** (about two cents). The earlier rejected authentication attempt reported zero tokens and adds approximately zero to this estimate. Rates: $0.40/input, $0.10/cached input and $1.60/output per million tokens, from https://developers.openai.com/api/docs/models/gpt-4.1-mini . The API billing dashboard remains authoritative. Reports are ignored `.cache/live-ai-attempt-1.json` through `-4.json` plus `.cache/live-ai-report.json`; they contain synthetic data only.

## Fixed during verification

The app previously converted provider authentication failures into a generic HTTP500. It now returns sanitized HTTP503 feedback explaining that the private backend key needs updating/restarting, without returning the provider body or credentials. The workflow remains resumable. A deterministic route test verifies this feedback, no expense write, error redaction and successful resume using a replacement mocked provider response.

Expense reads now supply authoritative household totals including active base salaries, matching ordinary-expense subtotals and explicit INR. Prompt/tool guidance distinguishes category versus subcategory comparisons and requires backend-calculated differences. Staff read tools expose lasting `staff_id` and separate `staff_month_id`; action schemas clarify which ID is required. Compound preparation passed after this guidance was corrected. Financial rules and normal application services were not changed.

The verification harness also needed corrections: `period_total` returns a `(total, has_records)` tuple; one stricter rerun stopped on a missing test import. Both harness errors were fixed, and their calls are included in the cost above. Assertions now check precise grocery source amounts and difference, rather than merely seeing any comparison evidence.

Normal regressions after the fixes: **48 passed, 1 skipped** (the paid live test is skipped unless explicitly enabled), plus Ruff clean. A new real-PostgreSQL regression verifies salary-inclusive tool totals and unambiguous identity fields. These deterministic tests do not substitute for the distinct live-provider evidence above. Live examples are sampled checks, not a guarantee of all future model answers or production certification.

## Optional future reruns

### New staff after a conversational confirmation loop

The `staff_creation_confirmation_loop` case seeds a prior synthetic conversation matching the reported repeated confirmation/refusal, then sends “Yes, do it as requested” to the real provider after adding the missing staff-creation capability. The retry passed in **2 live model calls**,4,650 input tokens (1,792 cached),38 output tokens; additional estimated cost **$0.0013832 USD**. It produced a single approval to add Melika as Housekeeper at exactly ₹2/month. No staff/salary/obligation was created before approval; approval created one of each, replay did not duplicate them, and no payment was recorded. Earlier conversation turns are deterministic synthetic history, not claimed as live generations. Report history was preserved in ignored `.cache/live-ai-before-staff-create.json`.

Normal PostgreSQL tests cover creation success/replay, cancellation, unknown-role rejection, stale concurrent duplicate and batch rollback. The feature reuses existing form validation/business services. Current evidence: **63 backend tests passed,1 paid test skipped;13 frontend unit tests and strict TypeScript passed**. A synthetic desktop/mobile preview fixture also covers the new creation card. Actual user staff data was not modified by testing.

### Recurrence with persisted malformed-ID history

Read-only inspection of the user's actual latest failed checkpoint established a different remaining cause: both staff reads succeeded with attendance dates, then the model submitted a truncated Meera UUID twice (10 rather than12 characters in its last group). The generic tool error concealed the invalid field, and the existing8-step limit was exhausted. No user proposal or attendance change was made during inspection.

The fix adds exact household-scoped short staff references resolved server-side before canonical approval validation, plus redacted field-level validation feedback. A deterministic regression submits the same malformed UUID shape, observes the specific `staff_id` error, repairs with exact references and reaches approval within8 steps without a financial write. Cross-household and unknown-reference rejection are covered.

A new live `clear_month_failed_history` test seeds that older generic-error/invalid-ID history deterministically in a disposable synthetic conversation, then submits the exact screenshot wording to the real provider in the same conversation. The live retry passed: two-action preview, no pre-approval mutation, correct approved clear+add, exactly-once replay. It required **3 live model calls**,8,161 input tokens (4,736 cached),101 output tokens; additional estimated cost **$0.0020052 USD**. Seeded history does not incur model calls and is explicitly not claimed as a live generation. This tests a retained failed conversation, unlike the earlier fresh-chat-only case. Prior report preserved as `.cache/live-ai-before-ref-fix.json`; current report contains this result.

### Bulk month-clear plus another person's absence

The screenshot request to clear Meera Singh's current-month absences and add a November10 absence for Sunita Sharma passed a separate live synthetic `clear_month_compound` test. It prepared a two-action approval, enumerated exact removal dates, left the database unchanged before approval, cleared only Meera's selected month and preserved Sunita's other dates, and replayed without duplicate writes. New absences in this test were explicitly non-deductible. The existing8-step budget was unchanged; the run needed **3 model calls**,4,895 input tokens (2,560 cached),149 output tokens; additional estimated cost **$0.0014284 USD**. Previous results were preserved in ignored `.cache/live-ai-before-bulk-clear.json`.

The fix adds a typed `clear_absences` action and date-level attendance in staff reads. Four real-PostgreSQL safety cases cover success/replay, cancel, stale calendar, and rollback when a second action fails. Current normal regression evidence: **54 backend tests passed,1 paid test skipped;9 frontend tests passed; TypeScript and Ruff passed**. No user account's records were modified to verify this fix.

### Attendance edit freshness regression

After a user reported stale repeated attendance answers, a separate live `attendance_freshness` case tested the same conversation before and after an external calendar edit: two absences produced no qualifying person, then adding a third non-deductible absence made the identical question identify Rahul Verma and three absences. Both chat requests left the financial snapshot unchanged; only the explicit calendar edit changed attendance. This passed against real OpenAI with four model invocations,5,200 input tokens (3,200 cached),80 output tokens; additional estimated cost **$0.001248 USD**. The backend now forces a fresh household read on follow-ups, and the threshold schema clearly means strictly greater than. Two deterministic PostgreSQL/API cases verify the change and fail-closed behavior if a model refuses to refresh; the normal suite is **50 passed,1 live test skipped**. The earlier38-call cost above excludes this separate regression. The previous latest report was preserved as `.cache/live-ai-before-freshness.json`; the current report contains the freshness result.

Keep `OPENAI_API_KEY` in private V3 `.env`. Restart `npm run dev` after environment changes. Never share the key in chat, source, screenshots, reports, or `.env.example`.

The opt-in test `backend/tests/test_live_agent.py` covers all scenarios above and tracks actual token usage. It uses the real model, not a mocked completion. It caps each model output at650 tokens and the run at24 attempted model calls/80,000 already-observed input tokens, and stops on provider errors. The input threshold is checked between calls, so the final call may exceed it. Resume it only when paid testing is intended:

```powershell
cd backend
$env:RUN_LIVE_AI='1'
$env:TEST_DATABASE_URL='postgresql+psycopg://home_expense:local-development-only@127.0.0.1:5433/home_expense_v3'
$testTemp=Join-Path '../.cache' ('live-pytest-'+[guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe -m pytest tests/test_live_agent.py -q -s --tb=short -p no:cacheprovider --basetemp $testTemp
```

Use only the disposable local test connection, never a remote or production destination. Tests refuse non-local hosts. On macOS/Linux use `export` for these flags and `./.venv/bin/python` for the same command. Standard test/CI commands do not set `RUN_LIVE_AI` and incur no API calls.

For lower-cost targeted reruns, set `LIVE_AI_CASES` to comma-separated case IDs such as `read_comparison_context,compound_approval_exactly_once`; omit it for all six scenario groups. Do not enable live tests for routine regressions.

## Five-day attendance rejection fixed (8 November 2026)

The actual persisted Veer failure showed one staff read followed by three identical five-date proposals. The model correctly selected November 6 through 10 with deduction enabled; the backend incorrectly treated all attendance dates in a month as one duplicate target. The unchanged eight-step limit then stopped retries.

Attendance targets now distinguish calendar days. Same-day duplicates/opposing changes and whole-month clear/day-edit combinations remain rejected. All actions are revalidated under the household lock before execution; subsequent day operations include earlier approved edits inside the same transaction. Existing flags are preserved. The proposal remains one atomic approval, with the final combined salary consequences on every affected card. Up to eight actions remain supported; longer ranges still require smaller reviewed batches.

Targeted real-provider `five_day_attendance` passed against an isolated synthetic Veer with INR2 monthly pay: five exact deductible dates, no pre-approval changes, explicit approval execution, all five dates persisted, replay unchanged, no payments. Two model calls; 3,677 input tokens (1,536 cached), 208 output; estimated USD0.0013428. No real household records or prior user conversations were rewritten. At INR2/month the established final whole-rupee rounding can leave remaining salary unchanged despite five deductible dates.
