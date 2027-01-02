# Home Expense Calculator V3 — persistent implementation record

## Resume here first

- Read this file before making changes. Update it after each meaningful implementation/checkpoint, including failures and blockers.
- User brief: `C:/Users/shivd/.codex/attachments/a8e7f832-7555-42ed-906d-f06c22ca93be/Pasted text.txt` (V3 modernization + integrated LangGraph agent).
- Original business spec: `C:/Users/shivd/.codex/attachments/703338a5-1dfc-4abc-873d-0497d2096577/Pasted text.txt`.
- Existing V2 source and audit: `home-expense/`, especially `SPECIFICATION.md`, `public/domain.js`, `server/`, `tests/`.
- Build V3 in a **new sibling `home-expense-v3/` folder**. Preserve V2 source, SQLite database, accounts and rollback path. Never operate on hxcal.com or deploy without explicit permission.
- Never read/print private `.env` contents. Existing V2 configuration uses `server/env.mjs`; adapt backend-only environment loading without copying credentials into source, builds, logs or frontend.
- No V3 functionality is complete until implemented and appropriately tested against real services. Mocks are permitted for deterministic LLM tests, not as finished database integration.

## Current status

**Active phase:** local delivery checkpoint complete; live-provider and independent readiness reviews remain.

Latest verified: **46 backend tests**, **8 frontend tests**, strict TypeScript, optimized Next build, Ruff and migration consistency passed. **Both Playwright workflows passed against the optimized build in49.7s**, including the previously failing payment refresh. Real local SMTP delivery verified. V2 source/database unchanged; actual migration remains dry-run-only. No live OpenAI request. PostgreSQL and Mailpit healthy. See the most recent work-log entry for process IDs, source checkpoint and exact remaining gates.

**Development workflow update:** root npm run dev now runs Compose PostgreSQL/Mailpit and native reload servers. Startup, real DB/proxy checks, hot reload, child failure cleanup and Ctrl+C port release verified on Windows.46 backend,8 frontend,4 launcher tests and2 browser flows passed; production build passed. Redundant V3 .bat scripts removed. See README for current startup; older launcher references below are historical. Native servers are currently stopped, containers remain healthy.

**Latest live AI status:** credential accepted. All requested categories have passing sampled live results across initial and targeted reruns; initial failures/fixes documented in docs/LIVE-AI-VERIFICATION.md.48 deterministic backend tests pass, paid test skipped by default, Ruff clean. Total accepted-run testing38 model calls/67588 input (27264 cached)/1778 output tokens, estimated0.0217008 USD including diagnosis. No real data, V2 change, import or deployment. Earlier blocked/key-missing statements below are chronological history.

## Protected baseline (completed before V3 request)

V2 is a working local Node.js/vanilla-JavaScript/SQLite application. It includes auth, monthly expenses, staff/attendance/advances, salary calculations, obligations/payment marking, reports/charts, alerts, avatars and a rich demo account. Existing documentation explicitly describes gaps. Its household data is one JSON document per account.

- Latest V2 verification: 16 Node tests passed during server-only environment configuration; earlier browser workflows passed.
- Demo account and credentials are in `home-expense/DEMO.md`; do not seed or alter real accounts as part of V3 audit.
- V2 `.env` exists and is private. Presence of a usable API key has **not** been checked; never infer validity from user statements or filename.
- Original audit artifacts in `home-expense/qa/` are historical snapshots and intentionally do not match all later changes.
- Earlier V2 server may still be running at localhost:4173. Do not terminate unrelated processes.

## Phase checklist

### Phase 1 — audit and architecture

- [x] Read V3 brief and record non-destructive boundaries.
- [x] Create persistent progress/resume record.
- [x] Finish V2 source/test/schema audit, including original business specification. Read-only SQLite inspection confirmed accounts/sessions/recovery/mail/households and one account/household; no record contents printed.
- [x] Create feature-parity matrix with source references and verification requirements (`docs/PARITY-AND-RISKS.md`).
- [x] Record financial ambiguities and compatibility decisions without silently changing rules.
- [x] Design Next.js/FastAPI/PostgreSQL architecture, authentication and migrations (design only; model implementation pending).
- [x] Design LangGraph tool contracts, persistent checkpoints, scoped approval and idempotency (architecture; executable contracts pending).
- [x] Record local prerequisites, migration risks and protected-data policy.

### Phase 2 — full-stack foundation

- [x] Isolated V3 folder and dependency declarations; installation/lock verification in progress.
- [x] FastAPI/Pydantic/SQLAlchemy/Alembic/PostgreSQL setup; real connection and initial migration verified.
- [x] Initial 20 normalized models, composite tenant references and constraints (further indexes/workflow models may be added).
- [x] Argon2id auth, sessions, CSRF, rate limiting and recovery verified against real PostgreSQL and local SMTP.
- [x] Next.js App Router/React/strict TypeScript/Tailwind/shadcn-compatible foundation, API proxy and real core screens; production build/typecheck pass.
- [x] Windows launch helpers, Compose and standard PostgreSQL setup instructions.
- [x] Backend/frontend test infrastructure and GitHub Actions backend/frontend/E2E workflow authored; CI itself not remotely executed.

### Phase 3 — application modernization

- [x] Backend core expense/staff/attendance/advance/payment services implemented and PostgreSQL integration-tested; further parity/hardening remains.
- [x] Decimal financial calculations and core report/dashboard endpoints; full historical/parity edge-case coverage pending.
- [x] Dashboard, charts, alerts, avatar and frontend workflows implemented; verification limits recorded.
- [ ] Verify feature-parity matrix and account isolation.

### Phase 4 — integrated AI

- [x] Backend-only OpenAI configuration and missing-key feedback; live access unverified.
- [x] LangGraph tools reuse normal domain services; scoped read/compare and typed proposal tools implemented.
- [ ] Full read/analysis, multi-step/conditional scenario coverage (basic scoped read and already-paid no-op tested).
- [x] Exact-action previews, explicit approvals/cancellation and transactional writes implemented; additional compound-consequence tests needed.
- [x] PostgreSQL checkpoint interrupt/rebuild/resume and receipt idempotency tested; API crash/retry/concurrency review still required.
- [x] Chat/history/approval/resume UI implemented and strict TypeScript checked; browser/route mocked-model coverage still expanding. Mocked-model graph+PostgreSQL tests pass; live provider check not performed.

### Phase 5 — hardening and delivery

- [x] Read-only V2 import/dry-run/reconciliation and rollback instructions implemented. Synthetic apply tested; actual source dry run only, no real import.
- [ ] Security/performance review, migrations/backup guidance.
- [x] Pytest, Ruff, Vitest, TypeScript, production build and critical browser workflow passed.
- [x] Provider-independent operations/deployment preparation documented; no deployment.
- [ ] Final readiness report with honest verification limits.

## Business rules to preserve pending documented decisions

- Same-period expense saves replace amounts; AI “add ₹X” must explicitly mean an increment and show resulting before/after values.
- Utility/staff obligations retain original amounts after expense/salary edits; attendance/advances do not silently adjust them.
- Advances deduct across all dates for lasting identity; no implied settlement or monthly reset.
- Base salary, net remaining salary and obligation amount are distinct.
- Original utility deletion removes unpaid obligations across periods; staff monthly deactivation deletes attached obligations including paid ones. These require explicit review warnings and preserved migration evidence.
- General reports exclude inactive salary rows; individual salary history includes them.
- Three-month average counts months containing zero-valued records and excludes months without qualifying records.
- Date-based spending alerts differ from period-based charts. V2 has known history-selection defects; document before changing.
- No automatic recurrence or month rollover is established.

## Tests and evidence

| Check | Last known result | Scope |
| --- | --- | --- |
| V2 Node tests | 16 passed in preceding task | Existing implementation only |
| V2 browser workflows | Passed in preceding tasks | Existing implementation only |
| V3 finance tests | 11 passed | Decimal salary/leap/clamp/average/aging/threshold/invalid amounts |
| V3 schema compile + finance suite | 12 passed after correcting expected20-table count | PostgreSQL DDL compilation plus finance; not full auth verification |
| V3 Ruff | Passed after formatting and FastAPI Depends configuration | Backend foundation |
| Docker PostgreSQL | Healthy; pg_isready accepting; Python SQLAlchemy/psycopg SELECT succeeded | New V3 database only, PostgreSQL17.11 |
| Alembic | Upgrade head succeeded; check: no new upgrade operations | Revision aa6c57a0749a, isolated V3 DB |
| V3 real PostgreSQL suite | 15 passed; warning only about pytest cache permissions | Finance/schema+3 auth integration tests; disposable UUID schemas only |
| V3 core financial API suite | 19 passed, no cache warning (`-p no:cacheprovider`) | Original obligation amounts, replacement/version conflict, idempotent payment, staff duplicates, attendance snapshot, advances, deactivation/history, cross-tenant FK, broad utility-removal scope |
| V3 Ruff after auth tests | All checks passed | app/ and tests/ |
| Frontend strict TypeScript | Passed after Recharts event signature correction | Next16.4.5 source |
| Frontend production build | Passed, all6 routes built | No deployment |
| Frontend Vitest | 3 passed | Auth success/error handling, API same-origin/CSRF transport |
| Frontend Vitest sandbox | First invocation failed resolving parent directories with access denied; outside-sandbox retry passed | Use approved elevated execution for Vitest on this machine |
| Playwright household E2E | Passed in58.5s | Real signup, monthly replacement, staff/attendance/advance, paid obligation, mobile navigation |
| AI approval service PostgreSQL tests | Total backend suite22 passed | No writes before approval; exact digest; cancel/stale; cross-account rejection; increment replay executes once |
| Ruff latest | 4 long strings pending in agents/approvals.py | Prior foundation clean; reformatting alone doesn't split string literals |
| LangGraph + approval suite | 25 backend tests passed | Real PostgreSQL saver survives connection/graph rebuild; mocked model only; scoped reads/context; already-paid no-op |
| Migration + graph suite | 27 passed | Synthetic read-only SQLite source hash preserved, financial reconciliation, original password login and Argon2id upgrade; rejects inconsistent source |
| Actual V2 migration dry run | Valid,1 account,0 errors, applied:false | `migration-reports/v2-review.json`, private/Git-ignored; source read-only; destination unchanged |
| Checkpoint setup | Completed | Dedicated v3_agent schema in isolated V3 DB; no financial data changed |
| Expanded backend baseline | 37 passed | Avatar decode/removal, effective-period alerts/dismissal, secret config/body limits, compound preview/atomic rollback/concurrent receipts, demo18-month history |
| Frontend expanded Vitest | 5 passed | Adds separate exact-approval control and missing-key disabled state; no provider call |
| Ruff current | Passed | Includes graph, approval, checkpoint and AI route source |

### Live installation checkpoint

- Backend uv sync **completed**: 77 installed packages, `backend/uv.lock` created; use `backend/.venv/Scripts/python.exe`. Versions include FastAPI0.162.2/Pydantic2.14.3/SQLAlchemy2.1.8/Alembic1.20.1/LangGraph1.2.20/checkpoint-postgres3.2.0. Set workspace uv caches for later installs.
- Frontend npm install **completed**: 204 packages, `frontend/package-lock.json` created. Node22.15; Next16.4.5. App pages still being implemented.
- Direct local CPython3.12.14 works. npm registry access works when using workspace cache. Next registry returned16.4.5 and this exact version was declared.
- Implemented but **not yet tested**: backend `Settings` with server-only legacy `.env` fallback (no key read/printed), PostgreSQL-only DB factory, Decimal financial services and ported acceptance tests. Frontend currently dependency declaration only, not a functioning app.
- Added PostgreSQL17/Mailpit Compose config. Docker now reachable using approved outside-sandbox execution; PostgreSQL startup in progress. Portable `embedded-postgres@17.6.0-beta.15` was installed into ignored `.tools/` while investigating fallback, but is not started/required now.
- New backend source since last update: 20 normalized SQLAlchemy tables; Alembic env/template (initial migration pending real DB); Argon2 auth/session/CSRF/recovery/rate limiting; FastAPI health/readiness and safe validation-error responses. These routes are **not yet integration-tested**; don't mark auth complete.

## Blockers and prerequisites

- System Python/py fails with Windows Store logon error. Workspace-local Python3.12.14 downloaded to `home-expense-v3/.python/cpython-3.12.14-windows-x86_64-none/`; use this runtime or uv configured with `UV_PYTHON_INSTALL_DIR` and `UV_CACHE_DIR` under V3. Global executable/registry installation failed, which does not invalidate the local download.
- Docker engine **works outside sandbox** (28.3.2, desktop-linux context). Docker and Python localhost database connections require `exec_command` require_escalated here. Original sandbox DB query hung and was explicitly interrupted (session92359); replacement query outside sandbox succeeded. Connect timeout5s added to engine/migration setup. No engine/user action needed.
- npm default cache gives EPERM outside workspace. Set `npm_config_cache` to `home-expense-v3/.cache/npm`.
- No hosting credentials are needed for local implementation. Do not block unrelated work on deployment credentials.
- **Live AI verification prerequisite:** backend configuration check returned `OpenAI key configured: False` (boolean only, no secret printed). The existing private V2 `.env` fallback has no usable nonblank key for this process. Continue all implementation and deterministic model tests; do not read `.env.example` for a real key or move a key from frontend/example files. User must eventually paste a real key into private V3 `.env` or the supported private V2 `.env` and restart. Default model gpt-4.1-mini is configurable. This blocks live OpenAI validation, not local development.
- A real OpenAI request is not authorized merely by this progress update; implement mocked tests and follow applicable OpenAI key handling guidance before any live check.

## Work log

### 2026-11-08 — V3 kickoff

- Read complete V3 request; user explicitly requests implementation beyond planning and regular progress updates.
- Selected sibling-folder strategy to avoid overwriting V2 or its data.
- Created this file at workspace root for cross-session discoverability.
- Archived source requirements and V2 implementation spec. Created architecture/parity/risk documents before V3 source implementation.
- Initial read-only SQLite metadata command failed due to shell quoting before opening the database; corrected query is pending. No financial records or secrets were printed.
- Corrected read-only query succeeded; schema/aggregate counts only inspected, no changes to V2. Archived requirements/specs and authored parity/risk/architecture documents. Phase1 complete.
- Started actual phase2 source: `backend/pyproject.toml`, app config/db/finance modules and finance tests; frontend package declaration; Compose and blank environment template. Dependency installers running as recorded above.
- Dependency installs completed. Added normalized models and auth/API foundation. First schema test discovered incorrect expected table count, corrected from19 to20. Initial Ruff formatting/default-dependency warnings being resolved.
- User available for Docker: read-only elevated check succeeded; started PostgreSQL Compose pull without touching V2 or production. Retain exact connection verification results once available.
- Container started successfully, health verified; real Python database connection verified. Alembic initial normalized revision generated. User instructed autonomous work overnight; keep this log current and do not treat silence as permission to deploy or alter V2.
- Applied initial Alembic schema and confirmed no model/migration drift. Real PostgreSQL integration tests passed for signup/login/logout, separate households, CSRF/Origin, Argon2id hashes, recovery consumption/session revocation, expired sessions and redacted validation errors. SMTP delivery mocked in this deterministic test (not claimed live-delivery verified). No public recovery inbox in V3.
- Added Next.js strict TypeScript/App Router auth screens, same-origin FastAPI proxy, Tailwind/shadcn-compatible Button primitive. Dashboard/core app and frontend verification remain unfinished.
- Implemented reusable tenant-scoped `HouseholdService` and per-operation schemas/routes; optimistic versions, household transaction locks, same-transaction audit events. Financial records are normalized, no JSON replacement API. Dependency transaction scope changed to function scope so commit occurs before success response.
- PostgreSQL API suite19/19 passed. Added Recharts workspace/dashboard/expense/staff/calendar/advance/report UI using real API values; no frontend authoritative salary/total calculations. Typecheck caught Recharts Bar callback type, corrected to data index; production build still pending.
- Added server-generated alerts (documented correction to period-effective salary selection), secure image decode/re-encode routes, annual reports and role attendance trend; these new additions require follow-up checks.
- Frontend production build/typecheck succeeded; Vitest3/3 passed. Read generated Next `frontend/AGENTS.md` and relevant shipped routing/proxy docs. Source-only generated instruction file is not a delegation request.
- Started local FastAPI8000 without access logging and Next3000 for browser QA. Playwright uses synthetic V3 signup account; V2 untouched. Current browser run18379 pending.
- Browser18379 initially failed at5s cold signup wait; second run14229 reached expense screen but selector `getByLabel` did not match nested select text. Diagnosed actual accessible combobox names and changed selectors, not business behavior. Third run23507 passed the full workflow. Retain test90s/expect15s cold-start budget.
- Implemented strict discriminated AI action schemas and an approval service (not yet graph-connected). Proposals are tenant/user-bound, digest-bound and30min-expiring; preview records original versions and consequences. No financial write occurs before approval. Execute locks/revalidates and commits a receipt with atomic mutations; retries return receipt.22-test PostgreSQL suite passed.
- Connected approval service to bounded LangGraph assistant/tools/approval graph using structured Pydantic tools, scoped service closures, explicit interrupts and deterministic approval execution. PostgreSQL saver uses dedicated `v3_agent` schema; initialize with `python -m app.agents.checkpoints` (setup command not yet run on primary V3 DB).
- New graph tests exposed a string-concatenation bug introduced while wrapping prompt literals; fixed with explicit joined sentence list.25/25 suite now passes; no claim based solely on mocked screens. PostgreSQL checkpoint test reopens saver and rebuilds graph before approval resume.
- Added authenticated AI conversation/history/chat/approval/resume routes. Financial writes share normal services. Conversation advisory locks added to serialize graph writers across workers; these newest API changes still need route-level verification. LangSmith tracing disabled for API graph runs. Default configurable model is gpt-4.1-mini (official model docs consulted), key remains backend SecretStr/legacy private env fallback. No real OpenAI request made.
- Added actual chat UI with persisted conversations, suggested questions, execution/error feedback, exact approval cards and cancel/resume controls; no fake token streaming. Added native-dialog avatar upload/removal and backend image re-encoding. Frontend typecheck passed after additions.
- Added conservative importer, private reports, deterministic source-ID maps/audit event, transactional reconciliation, and legacy standard-scrypt verifier with Argon2id login upgrade. Synthetic migration tests pass and source hash remains identical. First expanded run hit Windows default pytest temp ACLs; rerun with fresh `.cache/pytest-<uuid>` basetemp passed27/27.
- Ran actual V2 **dry run only**: valid1 account,0 errors, no destination write. Checkpoint bootstrap completed. Added production-config validation, request-body size limit, sanitized exception logging, migration/AI/operations docs and README. These latest security changes are under expanded test now.
- Expanded suite33/33 passed, then added compound-preview/failure/concurrency tests and a real PostgreSQL demo test:37/37 passed. Compound salary consequences now reflect the entire atomic action set, not isolated individual changes. Domain service money validation strengthened (not only Pydantic/UI checks).
- Frontend chat/approval tests5/5 and typecheck pass. Added chart subtotals/percentage data and historical role end-date filtering; these newest report changes require final regression/E2E confirmation.
- Added Next/FastAPI/SQL/AI deployment/backup/migration instructions and GitHub Actions backend/frontend/E2E jobs. CI not pushed/run externally. V3 demo seeder creates a separate synthetic account through real services; refuses existing accounts. Actual primary V3 demo creation still pending.
- Added backend chat-history cursor pagination and deterministic comparison totals/highest/category drivers, plus a context character budget. Latest changes require tests and frontend history pagination wiring. Restart backend62332 before browser checks; no reload enabled in that process.
- Explicit compatibility detail: same-month reactivation reuses its existing normalized salary row instead of creating another monthly duplicate. Keep this documented in parity register before declaring complete parity.

## Next exact steps

1. User configures private home-expense-v3/.env OPENAI_API_KEY and restarts backend. Never request/paste the key in chat or print env contents. Live-model interpretation and cost validation is still unverified.
2. Review docs/READINESS.md and docs/PARITY-AND-RISKS.md; independent security/accessibility/load/backup-restore checks and external SMTP remain review gates, not passed claims.
3. Before any actual V2 migration, review the private dry-run report and confirm a new destination. Existing source is read-only and no real import/deployment is authorized by this checkpoint.
4. GitHub CI is authored, not remotely run. Local V3 source has a checkpoint; no push/deployment.

### Overnight checkpoint � latest verification

- Full real-PostgreSQL suite: **40 passed in 17.87s**, including route-level graph retry, bad-digest rejection, exactly-once approval and simulated provider timeout/resume. No live OpenAI request.
- Frontend: **5 Vitest tests passed**, strict TypeScript passed, and optimized Next production build passed. Ruff passed; Alembic reports no model drift.
- Restarted owned backend on8000 with newest code (session55249). PostgreSQL remains healthy; started loopback Mailpit SMTP1025/inbox8025.
- Created primary V3 synthetic demo account (18 months) without overwriting other accounts: demo@home-expense.local / HomeDemo!2026. V2 remains unchanged.
- Added separate Windows start-services.bat, start-backend.bat and start-frontend.bat helpers; no global installation or deployment.
- Implemented operation idempotency receipts (21st normalized table) and applied migration; same key/body replays original result, changed body conflicts. Frontend retains retry keys for failed financial writes.
- Chat history pagination and evidence tables implemented. Core Playwright rerun pending session66048; expanded demo/profile/recovery checks still to perform. Live-provider validation still awaits a private backend API key.

### Final verification checkpoint

- Backend **43/43 passed in24.83s**; Ruff clean. Added denial tests for unpermitted tools/extra tenant fields and guards that stop over-budget contexts/steps before provider calls. Local-account demo login/recovery regression included.
- Frontend **7/7 passed** after financial nonce retry regressions (network/503 reuse, success/409 release); strict TypeScript passed. Final Next production build passed after valid-section route checks.
- Separate demo browser flow passed after correcting test option selection and disabling Next development indicator that covered avatar button. Core browser flow also passed earlier. Final two-test run on the optimized build pending session81889.
- Local Mailpit SMTP recovery delivery verified on synthetic demo without printing links/tokens. No external email or model request. Current owned processes: backend85180 on8000, optimized Next41875 on3000; dev38520 stopped intentionally before final build.
- Created DEMO.md, docs/HTTP-CONTRACT.md and docs/READINESS.md; updated financial compatibility/operations/AI docs and Windows launch helpers. Git initialized only in V3; private env/cache/report/runtime paths verified ignored; source commit pending.
- Master current status now reflects phase5 instead of stale phase2. Older chronological work-log statements are historical, not current blockers. System Python remains unusable; backend private venv works. Docker is healthy with PostgreSQL and Mailpit. Live OpenAI remains the only user configuration prerequisite.

- Optimized E2E: demo passed; core payment assertion failed because a report-years refresh request was reset by the proxy (ECONNRESET/500), not because payment failed. Trace confirmed payment200 and subsequent unpaid list excluded it. Added single safe GET retry, no-store requests, friendly non-JSON proxy failure handling, busy pay control and explicit saved-but-refresh-failed feedback. Regression/build/browser reruns pending; do not count latest optimized core pass yet. Initial non-secret V3 Git checkpoint979e08e created; no remote push.


### Completed local verification — 8 November2026

- Both optimized-build browser flows passed:2/2 in49.7s. Safe GET retry resolved transient proxy reset; mutations never automatically replay. Successful-save/failed-refresh feedback accurately distinguishes persisted changes from a stale view.
- Backend46/46 passed in23.02s including configuration typo/timeout guards. Frontend8/8 passed, strict types and optimized build passed. Key-configured boolean remains False; no provider call.
- Final owned processes: backend85180 port8000 (restart below for final config), optimized frontend95239 port3000. PostgreSQL17 and Mailpit healthy. Windows launchers available; demo credentials in V3/DEMO.md.
- Private env/runtime/cache/report paths checked ignored; staged-source key-pattern scan passed before initial checkpoint979e08e. No Git remote, push, deployment, V2 mutation or actual import.
- All local implementation is available for review. Formal production approval, live model quality/cost, external SMTP, restore rehearsal and independent security/accessibility/load reviews remain explicitly unverified.

- Final backend restarted as session30934 on8000; optimized frontend95239 on3000. Source checkpoint5af83e1 saved, clean working tree before this progress-note sync. No services deployed.


## Development workflow modernization � in progress

- User requests dev tooling only: Compose PostgreSQL/Mailpit, native hot-reloading Next/FastAPI, single V3-root npm run dev. Preserve V2, business/auth/schema/agent behavior.
- Added root dev-only npm package and cross-platform Node preflight/launcher using concurrently. Reuses backend/.venv, never auto-installs Python/dependencies or applies migrations. Checks ports, starts Compose with bounded readiness wait, then verifies configured PostgreSQL connection before native server launch.
- Added explicit migration/checkpoint helper commands and services:stop, plus launcher utility tests. Root dependency installation pending session59909. Existing .bat launchers retained until actual new workflow passes.


- First real hot-reload test found Uvicorn Windows CTRL_C_EVENT affected the sibling Next console. A hidden-console approach stalled reload; replaced Windows-only development adapter with already-installed WatchFiles, restarting only its owned no-window Uvicorn worker. Unix uses standard uvicorn --reload. No application or Python dependency changes. Native startup and API/Next/PostgreSQL/Mailpit connection checks passed; final reload/stop checks ongoing.
- Root concurrently updated to10.0.7 after9.2.1 audit finding; root npm audit now reports0 vulnerabilities. Launcher4 tests, frontend8 tests/typecheck and backend46 tests/Ruff passed. README expanded; .bat scripts still retained until final workflow verification.


- Windows source reload now verified: WatchFiles restarted backend PID8396 to44444 while Next stayed up; proxied PostgreSQL readiness and frontend HTTP passed afterward. Temporary Python reload probe removed. No business source content changed (frontend CSS touched only to trigger watcher).
- Added explicit frontend Turbopack root to avoid multiple-lockfile warning, development-only CI utility-test matrix for Windows/macOS/Linux, and native migration helpers. README describes startup/stop/first-time setup/no-download policy and Windows signal handling. Backend46 tests, frontend8, strict types and Ruff passed; root utility4 tests passed. Existing Playwright two-workflow regression running session2214 before shutdown verification/removing .bat launchers.


- New npm run dev workflow verified on Windows with actual Compose, existing venv and private environment. Browser regressions2/2 passed in31.6s. Injected failure only into a verified V3-owned backend worker; supervisor stopped Next and both native ports were released. Restarted and pressed Ctrl+C; both ports again released, PostgreSQL/Mailpit remained healthy. No unrelated processes killed.
- Verification complete before removing all three V3 .bat launchers. V2 launchers/source/database untouched. Root npm package is dev-only; production command paths unchanged. Windows adapter uses existing WatchFiles with owned no-window worker termination; Unix uses Uvicorn --reload. macOS/Linux manual verification unavailable; path/quoting tests cover platform branches and a CI matrix is authored, not run remotely.
- Final frontend build running after shutdown; documentation/progress final sync pending. Services remain running by design; native servers intentionally stopped after cleanup verification.


- Final optimized frontend build passed after dev shutdown. Cross-platform Python helper successfully ran Alembic check with no model drift. New root development dependency audit reports0 vulnerabilities. No financial/auth/schema/LangGraph source edits or V2 changes. The only Next config change is explicit frontend Turbopack root for nested lockfiles. Final native servers stopped intentionally; Docker services stay running per requested workflow. No live AI calls or secret contents read/printed.

## Live AI verification � user authorized

- Backend settings safely confirmed key configured=True, model gpt-4.1-mini; no key contents displayed. User explicitly authorizes small paid live tests using synthetic data only.
- Added opt-in RUN_LIVE_AI-gated test using existing isolated PostgreSQL fixture, real API routes, real OpenAI model, official saver and synthetic demo generator. Public/application tables and V2 untouched. Token callbacks impose24-model-call/80k-observed-input limits,650 output tokens/turn, no automatic provider retries; report synthetic answers/usage only in ignored .cache/live-ai-report.json.
- Testing read/comparison/context, exact single/compound/conditional approvals, pending resume/history, cancel and ambiguous-name clarification. Official model pricing verified for estimates (input0.40/cached0.10/output1.60 USD per1M tokens). Live run in progress; results not yet claimed.


### Live verification blocked by provider authentication

- Key safely recognized=True, configured model gpt-4.1-mini. No shell key or base-URL override present (booleans only inspected). Real first model call rejected with OpenAIAuthenticationError HTTP401. Stopped immediately; no repeated paid attempts and no live completion. One attempted call,0 reported usage tokens, estimated0.00 USD (billing dashboard authoritative).
- Read/comparison live case failed on provider auth; context, single/compound/conditional approval, ambiguity, cancellation/persistence/resume and live exactly-once assertions were not reached. No claim that these passed live. Synthetic test schema/checkpoints removed by existing disposable fixture; application/V2 data untouched; no deployment/import.
- Fixed discovered UX bug: graph catches established SDK/LangChain provider authentication exceptions, returns redacted actionable503 rather than generic500, and supports subsequent resume. New deterministic route regression verifies error redaction/no expense write/resume. Normal suite47 passed,1 live test skipped in26.60s. Ruff check/format pass.
- Added opt-in bounded real-provider synthetic test and docs/LIVE-AI-VERIFICATION.md with exact outcomes, cost and rerun instructions. Next user step: replace/correct private V3 .env API key and restart backend; never ask to paste a key in chat. Resume live test only after credential correction; no further live calls were made.


## Live AI retry � authentication now succeeds

- User requested retry. Key presence=True, real provider accepted gpt-4.1-mini. First accepted run18 model calls,24724 input/6528 cached/795 output tokens, estimated0.0092032 USD.
- Passed live: pending proposal persistence/resume/cancellation with zero extra model calls; single approval/replay exactly once; conditional paid/no-op; ambiguity between Sunita Sharma/Rao. Read assertion failed because test treated service period_total tuple as number; also observed USD output and missing authoritative grand total in expense read. Compound produced no proposal; diagnostic evidence required.
- Corrected test total assertion, exposed server-computed household/base-salary-inclusive total and matching subtotal in read tool, explicitly instructed INR and lasting staff identity, added schema field descriptions. No monetary business rules changed. Added private synthetic turn evidence and targeted LIVE_AI_CASES rerun support. Only two failing cases rerunning; first report preserved ignored .cache/live-ai-attempt-1.json. No V2/application data touched.


### Completed live retry and fixes

- All categories now have live passing evidence: read-only total, precise monthly groceries comparison/delta and contextual follow-up; single approval; three-action compound approval; conditional payment/already-paid no-op; Sunita-name clarification; cancellation; SQL-backed history/pending resume; no pre-approval finance writes and exactly-once receipt replay.
- Initial accepted run read assertion used the wrong total tuple, compound returned no proposal, and model used dollars. Fixed harness tuple; supplied deterministic household/ordinary subtotal and INR; clarified persistent versus monthly staff IDs. Targeted compound passed with3 calls.
- Manual answer review caught parent Food & Groceries total mixed with Groceries. Rejected weak initial pass, strengthened exact amounts/difference assertions and prompt distinction/backend compare requirement. One rerun hit missing harness import; corrected. Final targeted read/context passed in10.80s with correct103769 household total,11000 vs6380 groceries and4620 difference. Not a blanket reliability guarantee.
- Normal regressions48 passed,1 skipped in27.62s; Ruff check/format clean. Isolated synthetic schemas cleaned; source/application/V2 data untouched. No live provider errors in accepted retry runs. No additional paid calls needed.
- Five accepted-provider runs including all diagnostics:38 invocations,67588 input tokens including27264 cache reads,1778 output; estimated0.0217008 USD. Reports preserved ignored .cache/live-ai-attempt-1..4.json and latest live-ai-report.json. Initial prior401 adds no recorded tokens. Source checkpoint follows; docs updated, no production certification.

## Attendance freshness bug � user reproduction

- User reports repeated attendance question ignored a newly added third absence. Code allowed follow-up answers without any fresh tool query; prior snapshots remained in model context. Absence threshold field minimum_absences also ambiguously meant strict greater-than.
- Added enforced fresh read_household tool choice on first model call of follow-ups that have prior tool results; if ignored, return safe503 rather than stale facts. Renamed schema field absences_more_than with explicit strict threshold and retained legacy minimum_absences parsing for old checkpoints. Counts still include non-deductible absences; no salary/business rule change.
- Added actual API + PostgreSQL regression for same conversation:2 absences -> question -> UI/API edit adds third non-deductible day -> identical question returns person/count3. Separate model-refusal test verifies fail-closed. Full suite50 passed,1 skipped; Ruff clean. Live synthetic-only exact reproduction being verified with existing capped opt-in test; no user data modified.


- Live attendance_freshness reproduction passed in10.37s using isolated synthetic data: identical question before/after explicit attendance edit correctly changed from no qualifying staff to Rahul Verma with3 non-deductible absences.4 model calls,5200 input (3200 cached),80 output tokens, additional estimated0.001248 USD. No user/demo application records changed by tests.
- Running dev session66701 hot-reloaded backend successfully; proxied readiness returns200. Existing conversations are compatible via legacy threshold alias, and follow-ups now force a fresh scoped read. No need to clear chat or alter user data. Docs updated; normal suite50 passed/1 opt-in live skipped, Ruff clean.

## Bulk attendance request / execution limit � in progress

- User screenshot: remove Meera Singh all current-month absences and add Sunita Sharma November10 absence hit safe execution limit. Found missing bulk-clear action and missing date-level attendance in staff read; individual removals conflict on monthly target, making retries ineffective.
- Added typed clear_absences(staff identity, first-of-month period). Preview enumerates saved removal dates and salary consequences; exact snapshot/digest revalidated at approval; execution uses existing set_attendance service. Clear is one bounded action; other months and other staff retained. Staff tool returns saved attendance dates; guidance uses one bulk clear with other staff changes. Limits remain unchanged.
- Added tests for atomic clear+add, cancel, stale calendar and second-operation rollback. Normal regression running13708. Preparing exact synthetic live screenshot-case; no user data changes until an actual user approval.


- Bulk-clear fix verified:54 normal backend tests passed/1 live skipped in32.50s; frontend9 tests and strict types pass; Ruff clean. Four safety cases prove clear+other-person-add exact preview/no premature mutation, cancellation, stale rejection and complete rollback on second-action failure, with other-month attendance retained.
- Exact screenshot-style request passed real OpenAI in isolated synthetic data under unchanged8-step limit:3 model calls,4895 input (2560 cached),149 output tokens; estimated0.0014284 USD. Preview has2 actions and exact removed dates; approve executes once, replay leaves state unchanged. User's real/demo application records were not modified or auto-approved. Previous private report preserved before new run.
- Added clear-month UI label and regression verifying exact dates visible before approval. Staff query includes saved date/deduction map so no unavailable date-retrieval attempts are needed. No database migration, salary rule change, limit increase, V2 change or deployment. Running development stack reloads source; user should resubmit request and review the approval.

## Recurring bulk request � actual checkpoint diagnosis

- Read only the latest user conversation matching screenshot; verified new attendance dates and clear_absences were present, so hot reload was not the issue. Actual prepare_changes twice contained a malformed Meera staff UUID (last group10 instead of12 chars). Generic validation error hid which field needed repair, then budget8 ended. No proposal was created in that failed turn; no user records were modified during diagnosis.
- Added model-facing short staff_ref tokens, deterministically scoped to household+identity and resolved exactly inside authenticated backend before existing UUID-only approval/business services. Unknown references rejected, never guessed. Added redacted per-field ValidationError feedback instead of generic catch-all so repair can succeed.
- Exact truncated-UUID synthetic regression now reaches approval with corrected refs within existing8-step budget; no absence writes before approval. Normal55 tests passed,1 live skipped. Preparing real-model retry with persisted synthetic failed-history matching actual trace; old history seeded deterministically, only retry is live. Existing user's conversation/data not rewritten or approved.


- Recurrence fixed and verified against persisted failed-history path: clear_month_failed_history seeds prior generic failures with malformed UUID in a disposable conversation, then retries exact screenshot wording with real OpenAI.3 live model calls,8161 input (4736 cached),101 output tokens, estimated0.0020052 USD. Correct2-action proposal, no pre-approval writes, approved once/replay stable. No actual user history or records rewritten.
- Full normal regression56 passed,1 live skipped in32.71s; Ruff check/format clean. Includes exact malformed-ID repair within8 steps and foreign-household reference rejection. Valid legacy UUIDs/checkpoints remain compatible; canonical approvals and services unchanged. Root app health200 after automatic reload; no user approval executed.
- Docs now distinguish original fresh-chat pass from actual recurring malformed-ID cause. Previous report preserved .cache/live-ai-before-ref-fix.json. Source checkpoint follows. Frontend generated next-env.d.ts remains unrelated dev output and is not included in this fix.

## Clear approval presentation � in progress

- User asks for understandable attendance/salary before-after cards. Added dedicated attendance preview component: explicit remove/add descriptions, readable dates, Current/After approval table (absence count, deductible days, remaining salary), unchanged label, optional salary breakdown, advances explanation and prominent Proposed/not applied status. No frontend salary calculation.
- Backend now captures before/final comparison via shared calculate_salary. New previews bind version2 in digest. Existing version1 approvals revalidate using original shape; present() can derive display-only comparisons from bound saved snapshots without changing original action set/digest or reading current data as historical values. Incomplete legacy snapshots show explicit fallback.
- UI unit suite11 passed plus strict types; initial backend58 passed before extra legacy-render assertions. Current rerun83616 initially found missing test money/Decimal import and is being corrected; no application calculation failure. Added desktop/mobile browser preview test with synthetic intercepted API fixtures only; backend comparison/legacy checks use actual PostgreSQL. No live provider calls or user data edits.


### Approval presentation completed

- New attendance cards show explicit action/date, exact removal dates, Current vs After approval rows for total absences/deductible days/remaining salary, non-deduction text and unchanged-salary label. Salary breakdown separates base/absence/advance deductions. Proposed/not applied status prominent. No frontend financial arithmetic or user-record changes.
- Backend stores calculated comparison snapshots in preview_version2, bound to digest. Existing pending approvals retain original version1 digest/revalidation; display-only enrichment derives from bound snapshot data only. Legacy unchanged execute and externally-changed stale rejection tested; original action_set remains byte-semantically unchanged by presentation.
- Final tests:58 backend passed,1 paid live test skipped in33.96s;11 frontend unit tests passed; strict TypeScript and Ruff pass. Desktop/mobile synthetic browser approval test passed in2.6s; verified3->0 and3->4 rows, salary6733->7300 and6900 unchanged, exact dates and zero approval/write requests.
- Browser test found mobile chat-grid/input intrinsic width overflow. Added min-w-0 and minmax(0,1fr); retest passed at390px without document overflow. Screenshots in ignored .cache/approval-preview-desktop.png and mobile.png. Earlier test-only missing Decimal import corrected before final passing run.
- No OpenAI API calls, deployment, migration or V2 changes. Running dev stack auto-reloads source. User should refresh once to refetch existing pending preview display; no resubmission needed when its bound snapshots are complete.

- Additional UI guard: when an absence date is already in the bound saved snapshot, the card explicitly says no additional absence will be added and existing deduction setting is kept. Final frontend suite12/12 plus strict types pass. Backend58/58 and synthetic desktop/mobile browser check remain passing evidence; no business behavior changed.

## Staff creation confirmation loop � in progress

- User screenshot shows repeated yes/confirmation requests followed by refusal because no add_staff agent action existed. Adding typed name/role/monthly salary creation proposal via same service as normal UI; complete requests should prepare approval card, never execute on chat yes.
- Extracted read-only staff_creation_context from existing add_staff validation; ordinary creation and preview share exact duplicate/name/role/history behavior. Approval preview binds role, prior identity/month state, attendance/advance fingerprints, exact salary and unpaid obligation; execution calls existing add_staff transactionally. Current month only, no automatic payroll or recurrence.
- Staff reads expose available roles and catalog read supported. Role chosen by scoped exact name, not model-supplied role UUID. UI creation card explains exact INR2 per month, unpaid obligation and no payment sent; actual Melika account data unchanged during testing. Backend regression running53645; preparing synthetic live retry with seeded confirmation-loop history.


- Staff creation verified: full normal suite63 passed/1 paid skipped in35.92s, Ruff clean. Frontend13 tests and strict types passed. Safety coverage includes exact INR2 preserved, no pre-approval staff/obligation writes, cancelled creation, unknown role, stale external duplicate, atomic rollback after second-action failure and exactly-once replay/no payment.
- Live staff_creation_confirmation_loop passed in8.79s: old repeated yes/refusal context seeded deterministically, real retry prepared approval in2 provider calls,4650 input (1792 cached),38 output tokens, estimated0.0013832 USD. Explicit test approval created one staff/month/obligation; replay unchanged. No real Melika record created in application DB.
- Browser preview first failed because native dev servers had stopped during source reload. Restarted verified root npm run dev, session6310; readiness returned200. Rechecking desktop/mobile UI. Previous public .bat files remain removed; V2 unchanged. Shared service validation refactor retains original finance/identity behavior; no migration or automatic payment/recurrence added.

- Final browser pending-preview test passed desktop/mobile in14.0s including Add staff member, exact INR2/month and unpaid salary obligation, with zero approval writes. Strict types passed again. Restarted V3 stack remains available via localhost3000; existing user should retry in the same chat and use the explicit approval button. Source checkpoint saved next.

## Five-day attendance request � in progress

- Read-only inspection of the actual failed Veer checkpoint confirmed correct five dated actions were rejected three times by a month-level duplicate-target guard, exhausting eight steps. No user records changed.
- Allow distinct day targets in one atomic approval; still reject duplicate/opposing edits on the same day and month-clear/day-edit conflicts in either order. Execution uses the transaction's current attendance after full locked proposal revalidation, preserving earlier approved dates.
- Adding PostgreSQL regression and a synthetic live five-day retry; safety limit unchanged.

- Five-day fix completed: 71 backend tests passed, 1 opt-in paid test skipped in40.10s; Ruff clean. Eight new cases cover five-date execution, cancellation, stale state, third-action rollback, duplicate/opposing same-day changes and both clear/day overlap orders.
- Real OpenAI synthetic five_day_attendance passed in9.58s using2 calls, estimated USD0.0013428. All5 dates deductible, no writes before approval, exact-once receipt replay, no payments. Actual Veer records unchanged; existing financial rounding unchanged.
- Frontend/backend readiness200 after native hot reload. No frontend source/schema/financial formula/V2/deployment changes. Existing generated frontend/next-env.d.ts is unrelated and excluded from checkpoint. User can resend the same request and review one approval containing all five dated changes. Eight-action safety limit unchanged; longer ranges require smaller batches.

### GitHub V3 publication preparation — 17 November 2026

- Prepared a V3-only replacement of the GitHub repository's current source tree, based on its existing main commit so earlier versions remain in Git history. The local sibling V2 folder, resumes, resume-update scripts, private environment, databases, caches, and generated assets are excluded.
- Rewrote README in the previous GitHub README's feature-oriented style, renamed the project Household Expense Tracker, documented the implemented V3 stack and approval workflows, and omitted pictures. Preserved detailed local setup guidance in DEVELOPMENT.md.
- GitHub authenticated push dry-run succeeded using existing Windows Git credentials. Publication completion is verified separately against the remote main ref.
- Verification: 4 launcher tests and 13 frontend tests passed. Frontend tests required execution outside the restricted sandbox because esbuild could not resolve its configuration under the sandbox ACLs. No application implementation changed; backend and browser suites were not rerun for this publication.

### Vercel build repair — 17 November 2026

- Authenticated Vercel CLI access confirmed. Existing home-expense-calc project (prj_ZK7NqTORmyfljU44fOWD4BQ3ot4O) was configured with repository-root builds despite V3 Next.js living in frontend/.
- Changed only rootDirectory to frontend; retained the Next.js framework preset and other project settings. Redeployed the failed production source at commit 4f8f89a using the existing Git-backed deployment.
- Deployment dpl_8eeKjxEcC1EqdRkKdKxBwyLdKWAR reached Ready. Remote Next.js compilation, TypeScript, and static page generation passed. https://home-expense-calc.vercel.app returned HTTP 200. Existing production aliases also include hxcal.com and www.hxcal.com.
- Remaining runtime configuration: BACKEND_URL is absent from Vercel environment metadata and /api/health returned HTTP 404. The build error is resolved; hosted FastAPI/PostgreSQL and backend connection still need setup before account/financial workflows can work. No production database was provisioned or imported in this repair.

### Council quick fixes — 2 January 2027

- Saving a staff change no longer reports failure when only the refresh afterwards fails, which had invited a duplicate advance.
- Displayed money shows nonzero paise, including approval cards. Payroll rounding is unchanged.
- Switching assistant conversations clears the previous approval card at once and ignores late replies. Sending waits for the opened history.
- Returning staff are matched ignoring letter case, preferring an exact spelling. Existing duplicate people are not merged.
- Alerts name their month and disappear once no longer true. No schema migration. Automated backups were excluded at the owner's request.
