# Home Expense Calculator V3: complete learning roadmap

Repository inspection: 8 November 2026. This is a curriculum and source-reading guide, not the full lesson series. Work through the lessons in order; each module ends with a concrete proof of understanding. No application changes are required to follow the reading path.

## How to use this roadmap

Paths are relative to `home-expense-v3/` unless prefixed with `../`. References such as `backend/app/services/household.py:120` mean the named symbol starts at that line in the inspected checkout. Line numbers will drift; use the symbol name to relocate it. Markdown links resolve relative to this document. Start with the named entry points, then read their imports, callees, callers, and relevant tests.

For each module, the concepts list is a study checklist; the lessons divide it into manageable sessions, usually 45–90 minutes. A beginner may need multiple sessions per lesson. Produce notes, diagrams, worked examples, and answers before attempting a separate rebuild. Exercises proposing implementations belong in a separate learning directory or disposable checkout later, not in this application. Database/browser exercises use synthetic accounts and disposable local test schemas. Live AI exercises incur cost and are optional; they are not prerequisites for understanding the graph.

Evidence labels used throughout:

- **Documented:** an explicit requirement or decision in the repository, especially [ARCHITECTURE.md](ARCHITECTURE.md), [PARITY-AND-RISKS.md](PARITY-AND-RISKS.md), [AI.md](AI.md), or [OPERATIONS.md](OPERATIONS.md).
- **Observed:** behavior visible in the implementation. This establishes what happens, not the author's historical motivation.
- **Inferred:** a plausible engineering reason; it is not a recorded decision.
- **Review question:** a limitation, ambiguity, or possible improvement to investigate, not a confirmed vulnerability or an instruction to change behavior.

This guide covers V3 authored source, migrations, tests, developer scripts, dependency/configuration files, CI, and documentation. The sibling V2 source is historical context and importer input, not another V3 runtime. Generated `.next`, installed packages, virtual environments, lockfile dependency trees, screenshots, caches, private `.env` values, and real databases are not lessons to memorize. Understand what creates and protects them. Private environment values are intentionally not reproduced here.

## Prerequisite map

| Order | Module | Lessons | Depends on |
|---|---|---|---|
| 1 | Product language and repository orientation | 1.1–1.3 | None |
| 2 | Programming, web, and runtime foundations | 2.1–2.4 | 1 |
| 3 | System architecture and trust boundaries | 3.1–3.3 | 1–2 |
| 4 | Money, dates, and deterministic accounting | 4.1–4.4 | 2 |
| 5 | Relational data model | 5.1–5.4 | 3–4 |
| 6 | SQLAlchemy, migrations, and transactions | 6.1–6.3 | 5 |
| 7 | FastAPI contracts and request lifecycle | 7.1–7.3 | 3, 6 |
| 8 | Authentication, sessions, and recovery | 8.1–8.4 | 5–7 |
| 9 | Household scoping and authorization | 9.1–9.2 | 8 |
| 10 | Expenses, obligations, and payments | 10.1–10.3 | 4, 6–9 |
| 11 | Staff, attendance, advances, and history | 11.1–11.4 | 10 |
| 12 | Reports, charts, alerts, and query behavior | 12.1–12.3 | 10–11 |
| 13 | Frontend structure, React, and transport | 13.1–13.4 | 2–3, 7–8 |
| 14 | Frontend workflows, accessibility, and presentation | 14.1–14.4 | 10–13 |
| 15 | Concurrency, versions, retries, and receipts | 15.1–15.3 | 6, 10–14 |
| 16 | LLM foundations and closed tool contracts | 16.1–16.3 | 9–12, 15 |
| 17 | LangGraph orchestration and persistence | 17.1–17.4 | 16 |
| 18 | Approval previews and atomic execution | 18.1–18.4 | 15–17 |
| 19 | Full request walkthroughs and failure analysis | 19.1–19.3 | 10–18 |
| 20 | Testing and quality evidence | 20.1–20.4 | 4–19; read tests throughout |
| 21 | Migration and synthetic demo data | 21.1–21.3 | 5–12, 20 |
| 22 | Local development and process supervision | 22.1–22.3 | 2–3, 6–8 |
| 23 | CI, deployment, operations, and privacy | 23.1–23.4 | 15, 17–18, 20–22 |
| 24 | Rebuild plan and architecture defense | 24.1–24.3 | All previous modules |

Testing is listed late for synthesis, but every module should use its linked tests as executable examples. You can study local startup in module 22 early if you need a running synthetic environment; understand its non-destructive boundaries first.

## Architecture at a glance

```mermaid
flowchart TD
    U[User in browser] --> N[Next.js App Router / React UI]
    N -->|same-origin /api requests; cookies and CSRF| P[Next server rewrite]
    P --> F[FastAPI middleware and routers]
    F --> A[Session authentication / household context]
    A --> H[HouseholdService]
    H --> C[Pure Decimal financial functions]
    H --> D[(PostgreSQL application tables)]
    A --> G[AI conversation API / LangGraph]
    G -->|bounded read_household| H
    G -->|prepare_changes| V[ApprovalService preview]
    V --> D
    G --> I[interrupt: explicit approval control]
    U -->|approval ID + digest + decision| I
    I --> E[Locked revalidation / transactional execution]
    E --> H
    E --> R[Durable action receipt / audit]
    R --> D
    G <--> K[(Official PostgreSQL checkpoints: v3_agent)]
    G <--> O[OpenAI: selected context and tool results]
    F --> S[SMTP password recovery]
    S --> M[Mailpit locally / configured SMTP elsewhere]
```

The browser is a presentation/input layer. FastAPI owns authentication, tenancy, validation, and finance. The model selects allowed tools; it is not an authorization system or accounting engine. Application messages, graph checkpoints, approvals, audit events, and receipts have different purposes. They do not form one distributed database transaction. A committed execution receipt bridges financial success and potentially interrupted graph completion.

The root Node package supervises development; it is not the backend. Compose starts PostgreSQL and Mailpit, not application containers. V3 does not use Supabase. The sibling V2 and its SQLite database remain separate.

## Database relationship diagram

The diagram uses actual SQL table names. Every tenant table below also carries `household_id`; relationship arrows alone omit that repeated household relationship for readability. `rate_windows` is independent operational storage. Avatar bytes live on `users`, not in a separate assets table.

```mermaid
erDiagram
    users ||--o| households : owns
    users ||--o{ sessions : authenticates
    users ||--o{ password_resets : recovers
    users ||--o{ approvals : reviews
    users ||--o{ audit_events : acts
    households ||--o{ categories : scopes
    categories ||--o{ subcategories : contains
    subcategories ||--o{ monthly_expenses : classifies
    subcategories ||--o{ staff : defines_role
    staff ||--o{ staff_months : has_monthly_salary
    staff ||--o{ absences : has_calendar
    staff ||--o{ advances : receives
    subcategories o|--o{ obligations : utility_source
    staff_months o|--o{ obligations : salary_source
    obligations ||--o| payments : recorded_once
    households ||--o{ alerts : scopes
    households ||--o{ conversations : scopes
    conversations ||--o{ messages : contains
    conversations ||--o{ approvals : proposes
    approvals ||--o| action_receipts : executes_once
    households ||--o{ operation_receipts : deduplicates_requests
    households ||--o{ audit_events : records
    rate_windows {
        string key PK
        datetime starts_at
        int count
    }
    monthly_expenses {
        uuid id PK
        uuid household_id FK
        uuid subcategory_id FK
        date period
        numeric amount
        int version
    }
    obligations {
        uuid id PK
        uuid household_id FK
        uuid subcategory_id FK "nullable"
        uuid staff_month_id FK "nullable"
        numeric amount
        datetime paid_at "nullable"
        datetime removed_at "nullable"
        int version
    }
    approvals {
        uuid id PK
        uuid household_id FK
        uuid user_id FK
        uuid conversation_id FK
        jsonb action_set
        string digest
        string status
        datetime expires_at
    }
```

`Household.owner_id` is unique: this version models one household per owner, without membership roles. Exactly one of an obligation's `subcategory_id` and `staff_month_id` must be non-null. The database does not enforce that the subcategory is named Utilities; the service enforces that category rule. Composite foreign keys pair household with child identifier. UUID uniqueness alone would not prevent an association with a foreign household.

The model has **21 application tables** in `backend/app/models/tables.py`, including `operation_receipts` added by the second migration; `test_models.py` asserts this count. Official checkpoint tables are created separately by `PostgresSaver.setup()` in `v3_agent`; do not invent application foreign keys to its internal tables. The architecture document mentions planned import batches/source mappings and avatar assets; actual import mapping is audit JSON, actual avatars are user columns, and no separate corresponding model classes exist. Audit `record_id` is a generic UUID without a foreign key to each financial table; audit rows can survive record deletion. Arrow cardinalities describe supported associations, not proof that every parent has children.

## Module 1 — Product language and repository orientation

**Lessons:** 1.1 What the product records; 1.2 Inventory the repository; 1.3 Requirements versus implementation versus verification.

**Concepts:** expense, accounting period, category/subcategory, household help role, lasting staff identity, monthly salary row, absence/deduction flag, advance, obligation, payment, historical report, alert, conversational proposal. Learn the difference between “saved,” “paid,” “calculated,” and “approved.” Learn source file versus generated artifact, repository root versus workspace root, local versus production, dependency manifest versus lockfile.

**Source:** [README.md](../README.md), [ORIGINAL-BUSINESS-SPEC.md](ORIGINAL-BUSINESS-SPEC.md), [V3-REQUIREMENTS.md](V3-REQUIREMENTS.md), [V2-AS-BUILT.md](V2-AS-BUILT.md), [PARITY-AND-RISKS.md](PARITY-AND-RISKS.md), [READINESS.md](READINESS.md), V3 `PROGRESS.md` and workspace `../PROGRESS.md`. Compare V2 `../home-expense/public/domain.js` and `../home-expense/server/household.mjs` only after learning V3's current rules.

**Problem and rationale:** documented compatibility requirements explain why familiar accounting expectations sometimes do not apply. Original obligations survive later amount edits; advances are all-time; there is no automatic monthly rollover. These are deliberate product policies, not accidental rounding artifacts.

**Alternatives/trade-offs:** a true cash-flow ledger, current-month advance settlement, recurring salaries, or shared-household roles could be reasonable products, but would change semantics, data, UI, and tests. A rewrite must first choose compatibility or an explicitly changed policy.

**Interactions/details:** later work-log entries can supersede opening progress summaries. The inspected latest V3 log records 71 backend tests passing and one paid test skipped; older READINESS counts describe earlier snapshots. These are recorded results, not newly executed checks. IDE tabs can reference removed files: V3 `.bat` launchers are historical; root `npm run dev` is current.

**Exercise:** make a glossary and classify ten actions by which records and totals they affect. Mark each claim as requirement, code behavior, or test evidence.

**Before proceeding:** Why can spending, remaining salary, and unpaid obligations differ? Which directory is V3? What does a passing local test fail to establish?

## Module 2 — Programming, web, and runtime foundations

**Lessons:** 2.1 Python essentials; 2.2 JavaScript/TypeScript essentials; 2.3 Browser/HTTP essentials; 2.4 Processes and packages.

**Concepts:** values/types, mutability, functions, scope/closures, classes/inheritance, imports/packages, exceptions, iterators/generators, decorators, context managers, dataclasses, type annotations, unions, `Literal`, `Annotated`, `TypedDict`; objects/arrays/maps/sets, destructuring, modules, promises, `async`/`await`, callbacks, JSX, optional values, generic types, event handlers. HTTP method/path/query/headers/body/status, JSON serialization, DNS/loopback/ports, origins, cookies, TLS, client/server execution, environment variables, process working directory, signals, virtual environments, npm/uv and lockfiles.

**Source:** `backend/app/services/finance.py:12` (`money`), `backend/app/core/db.py:19` (`get_db` generator), `backend/app/agents/actions.py:107` (`ChangeSet`), `frontend/src/lib/api.ts:9` (`api<T>`), `frontend/src/components/workspace.tsx:41` (`Workspace`), `scripts/dev-utils.mjs:7` (`pythonPath`). Read all three `package.json`/`pyproject.toml` manifests and `frontend/tsconfig.json:1`.

**Problem and rationale:** these language features express strict inputs, safe resource cleanup, asynchronous UI requests, and reusable components. Observed: the backend uses synchronous SQLAlchemy sessions even though some HTTP handlers/middleware are async. `async` in the UI does not imply nonblocking backend database execution.

**Alternatives/trade-offs:** JavaScript without TypeScript reduces setup but removes static checks; async SQLAlchemy can help I/O concurrency but adds lifecycle complexity; a single-language Node stack reduces language switching but is not this implementation.

**Interactions/details:** Python annotations and TypeScript types are not equivalent to runtime validation. `api<T>` casts a decoded response; it does not prove its shape. JSON has no Decimal or date type. Browser `Number` is used for display/charting, not authoritative finance.

**Exercise:** annotate a sample request from form strings through JSON, UUID/date/Decimal validation, SQL values, and JSON response. Draw which process executes each statement.

**Before proceeding:** What does `yield` let FastAPI clean up? What can reject a request at runtime? How does a relative `/api` URL choose its host? Why does an imported module sometimes perform initialization?

## Module 3 — Architecture and trust boundaries

**Lessons:** 3.1 Trace runtime boundaries; 3.2 Map dependencies; 3.3 Separate intention from implementation.

**Concepts:** layered architecture, separation of concerns, dependency injection, service layer, pure domain calculation, persistence adapter, trust boundary, authoritative source, configuration boundary, same-origin proxy, local monorepo-style layout, operational versus financial state.

**Source:** `backend/app/main.py:17` (`app`), `backend/app/api/dependencies.py:9` (`service`), `backend/app/services/household.py:40` (`HouseholdService`), `backend/app/services/finance.py:1`, `frontend/next.config.ts:3`, `compose.yaml:1`, `docs/ARCHITECTURE.md` and `docs/AI.md`.

**Problem and rationale:** documented: normal APIs and AI tools share finance, scope, and transactions; no provider key or authoritative finance belongs in the browser. Inferred: a layered monolith keeps one local transactional database and a relatively small operational footprint.

**Alternatives/trade-offs:** a Next-only backend simplifies deployment but changes the Python/graph integration; microservices isolate scaling/failures but complicate consistency; direct browser database access requires another authorization architecture. Separate repository classes could isolate persistence, but observed `HouseholdService` issues SQLAlchemy queries directly; “repositories” in design prose is not evidence of a repository package.

**Interactions/details:** API schemas are strict on input; current response construction often uses dictionaries plus `serial`, not declared Pydantic response models. The architecture document's response-schema intention should not be confused with universal implementation. Main middleware protects requests, services enforce domain rules, database constraints protect persisted associations.

**Exercise:** redraw the architecture from memory and label each edge with data, credentials, and validation responsibility.

**Before proceeding:** Where can an untrusted household identifier enter? Which parts can run without OpenAI? Which parts can run without PostgreSQL? Why is a proxy useful even with two servers?

## Module 4 — Money, dates, and deterministic accounting

**Lessons:** 4.1 Money representation; 4.2 Salary calculation; 4.3 Period aggregation; 4.4 Calendar boundaries.

**Concepts:** binary floats versus base-10 Decimal, precision/scale, finite values, quantization, half-up versus floor rounding, intermediate precision, clamping, immutable calculation results, actual month lengths/leap years, date versus timestamp, UTC versus household timezone, first-of-month accounting keys, calendar aging, zero record versus absent record, strict thresholds.

**Source:** `backend/app/services/finance.py:12` (`money`), `:24` (`SalaryResult`), `:34` (`calculate_salary`), `:46` (`monthly_average`), `:53` (`aging`), `:66` (`spending_increased`); `backend/app/services/household.py:41` (`today`/`period`), `:475` (`period_total`), `:629` (`shift_month`), `:634` (`chart_slices`); `backend/app/schemas/household.py:8` (`Amount`); `backend/tests/test_finance.py`.

**Problem and rationale:** documented: backend Decimal/NUMERIC accounting avoids browser arithmetic as the source of truth. Salary is `max(0, round_half_up(base - base*deductible_days/days_in_month - all_time_advances))` to whole INR; do not round daily rate first. For base 9000, a 30-day month, two deductible absences and 1000 advances, remaining salary is 7400.

**Alternatives/trade-offs:** integer minor units also store money exactly but division/rounding still need explicit policy; per-day rounding can accumulate a different deduction; per-period advance settlement is a different product rule. Timestamp-based aging introduces DST errors that calendar-day aging avoids (documented correction).

**Interactions/details:** `money` rejects floats, booleans, negatives, non-finite values, more than two decimals, and amounts above one billion; zero is valid except for advances. Database scale alone is not the whole business validation. Salary deduction can retain fractional precision while the final remaining amount is whole rupees. An absence with `deduct=False` counts toward absence alerts but does not reduce salary. Average floors the last-three-month qualified total; a recorded zero qualifies, an empty month does not. Aging recent is 0–29 days, older is 30–59; future and >=60-day obligations remain in overall total but neither displayed bucket. Spending alert means strictly greater than 115% with a positive previous total.

**Exercise:** work out February leap-year salary, a tiny INR2 salary with five deductible absences, a clamped negative result, exact 30/60-day ages, zero versus empty averages, and December/January shifts. Compare with test expectations.

**Before proceeding:** When is rounding performed? Why does attendance sometimes leave displayed salary unchanged? Why need decimal strings over HTTP? Why is INR independent of timezone?

## Module 5 — Relational database design

**Lessons:** 5.1 Relational fundamentals; 5.2 Financial entities; 5.3 Identity/security entities; 5.4 AI and operational entities.

**Concepts:** table/row/column, primary/foreign/composite keys, candidate keys, nullability, uniqueness, indexes, normalization, one-to-many/one-to-one associations, referential integrity, check constraints, UUIDs, NUMERIC, timezone-aware timestamps, JSONB, binary storage, soft deletion, provenance, schema namespaces.

**Source:** `backend/app/models/tables.py`: `Base:30`, `Row:34`, `Tenant:39`, `scoped_reference:43`; `User:47`, `Household:56`, `Session:62`, `PasswordReset:70`, `RateWindow:77`; `Category:84`, `Subcategory:93`, `Expense:104`, `Staff:120`, `StaffMonth:131`, `Absence:149`, `Advance:162`, `Obligation:176`, `Payment:195`; locate `Alert`, `Conversation`, `Message`, `Approval`, `ActionReceipt`, `AuditEvent`, `OperationReceipt` in the remainder of the same file. Cross-check both Alembic revisions and `backend/tests/test_models.py:6`.

**Problem and rationale:** documented: normalized rows and constraints replace V2 whole-household JSON storage. Persistent staff identity separates “which person?” from “which month's salary?”; original obligations separate amount owed at creation from later expense edits. JSONB is used for variable snapshots and receipts, not to restore a single household blob.

**Alternatives/trade-offs:** document storage eases schema flexibility but weakens relational constraints; event sourcing provides replay/history but adds projections and migration complexity; database-level row security adds defense but requires role/session policy design. Current tenancy uses application predicates plus composite references; do not assume PostgreSQL RLS is configured.

**Interactions/details:** monthly expense uniqueness is household+subcategory+period; staff-month uniqueness is household+staff+period; absence uniqueness is household+staff+day; payment uniqueness is household+obligation. Period day=1 checks exist on expenses and staff months, not every date column. Staff normalized-name duplicate policy is in service logic under household locking, not a global unique-name constraint. Operational receipts are household-key scoped. Reset/session keys are digests rather than UUID primary keys. Audit generic record IDs do not imply a live relational association.

**Exercise:** build a data dictionary for all 21 tables: purpose, key, scope, mutable fields, checks, indexes, retention implications, and which service writes it. Identify invariants enforced only in Python.

**Before proceeding:** Why is `(household_id,id)` unique when `id` already is? What invalid associations does a composite FK block? Why not persist remaining salary? What does nullable `removed_at` mean separately from `paid_at`?

## Module 6 — SQLAlchemy, Alembic, and units of work

**Lessons:** 6.1 Map and query objects; 6.2 Follow a transaction; 6.3 Evolve schema explicitly.

**Concepts:** ORM mappings, engine/pool/session distinctions, identity map, `select`, joins, scalar versus row results, flush versus commit, rollback, context managers, request-scoped dependency cleanup, locks, migration revisions/head, DDL versus DML, metadata drift, offline SQL generation.

**Source:** `backend/app/core/db.py:10` (`session_factory`), `:19` (`get_db`); `backend/app/models/__init__.py`; `backend/alembic.ini`; `backend/alembic/env.py:10` (`run`), `script.py.mako`; `versions/aa6c57a0749a_initial_normalized_schema.py:9` (`upgrade`) and `:286` (`downgrade`); `versions/fde064e2fad0_scoped_operation_receipts.py:9` (`upgrade`); `backend/app/services/household.py:47` (`lock`).

**Problem and rationale:** documented: PostgreSQL-only integration and explicit schema initialization. Observed: cached engine/sessionmaker, pool pre-ping, five-second connect timeout, `expire_on_commit=False`, commit after dependency yield, rollback on exceptions. Financial operations normally join the caller's transaction; specific AI and rate-limit paths commit explicitly.

**Alternatives/trade-offs:** autocommit per statement cannot atomically save expense+obligation+audit; one transaction for an entire AI conversation would hold resources across human delays; automatic startup migrations simplify demos but add deployment races. An async ORM may improve concurrency but does not remove transaction design.

**Interactions/details:** `flush` obtains IDs and sends SQL while still allowing rollback. Test fixtures create metadata directly, so migration correctness also needs Alembic checks/tests. Production runtime users should not retain bootstrap DDL rights. `pool_pre_ping` checks connection health, not schema compatibility.

**Exercise:** annotate every flush/commit/rollback in signup, set expense, approval execution, and rate limiting. Draw transaction boundaries and determine what survives a failure after each boundary.

**Before proceeding:** Is a flushed row durable? What does `get_db` roll back? Which paths bypass a single end-of-request commit? Why isn't a downgrade a safe data rollback plan?

## Module 7 — FastAPI contracts and request lifecycle

**Lessons:** 7.1 Routing and dependency injection; 7.2 Validation/serialization; 7.3 Middleware and error contracts.

**Concepts:** ASGI, application/router, route prefix, path/query/body parameters, request/response types, Pydantic v2 schemas/validators, bounds, unknown-field rejection, HTTP status semantics, dependency caching and cleanup scope, sync handlers versus async handlers, OpenAPI, response serialization, middleware ordering, liveness/readiness.

**Source:** `backend/app/main.py:17–78` (`app`, `security_boundary`, `validation_error`, `unexpected_error`, `health`, `ready`); `backend/app/api/dependencies.py:9`; `backend/app/api/household.py:24` (`period_value`) and all route decorators; `backend/app/schemas/household.py:11` (`Input`), auth schemas; `backend/app/core/body_limit.py:5`; [HTTP-CONTRACT.md](HTTP-CONTRACT.md).

**Problem and rationale:** documented: a typed backend contract validates requests before domain execution. Observed: `Input.extra='forbid'`, sanitized validation field/message output, allowed Host middleware, allowed Origin on mutations, security headers, no-store responses. Inferred: function-scoped dependency cleanup makes transaction completion part of request handling before the response is finalized.

**Alternatives/trade-offs:** hand-written validation is flexible but repetitive; permissive unknown fields ease evolution but conceal malformed/overreaching inputs; universal response models strengthen output contracts but require more schema maintenance than current dictionary responses.

**Interactions/details:** public auth mutations need Origin even without a session. Authenticated writes also need CSRF. `period_value` requires canonical `YYYY-MM`; graph accounting-month parsing has different accepted shapes. `/api/health` does not query DB; `/api/ready` runs `SELECT 1`, not a complete migration/provider readiness check. Request body limit is 3 MiB with both declared length and streamed byte counting. Early rejection paths deserve separate header/error tests; do not assume every response traverses all middleware branches identically.

**Exercise:** inventory every route by method, parameters, schema, dependency, return shape, and likely 401/403/404/409/422/429/503 failures. Trace invalid date and oversized-body requests without running a server.

**Before proceeding:** Which layer rejects an unknown JSON field? Why can a healthy API fail a business request? What is actually guaranteed by a TypeScript response type? What executes before a handler?

## Module 8 — Authentication, sessions, and recovery

**Lessons:** 8.1 Password verification and signup; 8.2 Sessions/cookies; 8.3 CSRF and origins; 8.4 Recovery and legacy accounts.

**Concepts:** authentication versus authorization, password hashing versus encryption/digests, salts/work factors, Argon2id, legacy scrypt, dummy verification, cryptographic randomness, opaque sessions versus JWT, token digest storage, expiry/revocation, HttpOnly/Secure/SameSite/path, CSRF token binding, origin versus host, constant-time comparisons, enumeration resistance, SMTP/STARTTLS, one-use secrets.

**Source:** `backend/app/core/security.py:18` (`digest`), `:22` (`verify_password`), `:36` (`create_session`), `:68` (`authenticated`); `backend/app/api/auth.py:22` (`session_response`), `:31` (`signup`), `:57` (`login`), `:77` (`session`), `:82` (`logout`), `:95` (`forgot`), `:133` (`reset`); `backend/app/schemas/auth.py`; `backend/app/services/rate_limit.py:11`; `frontend/src/components/auth-form.tsx:8`; `backend/tests/test_auth_integration.py`.

**Problem and rationale:** documented: server-revocable opaque sessions, session-bound CSRF, explicit trusted origins, no public recovery inbox, password upgrade only after valid legacy login. New account creation atomically creates user, household, catalog, and session.

**Alternatives/trade-offs:** JWTs can reduce database reads but revocation becomes more complex; hosted identity providers reduce password implementation work but introduce external policy/integration dependencies; storing raw session/reset tokens exposes immediately usable credentials on DB disclosure. Hashing a high-entropy token with SHA-256 is a different problem from hashing a low-entropy human password.

**Interactions/details:** `hx_session` is HttpOnly; `hx_csrf` is readable and returned in auth/session responses. CSRF is checked against the session's stored hash. Production requires Secure cookies and HTTPS origins. Login/recovery permit legacy local-domain email syntax while signup uses `EmailStr`. Recovery uses a one-hour token; reset locks it, replaces password, deletes all sessions and reset tokens transactionally, and clears browser cookies. Missing account and SMTP failure return the same recovery message; uniform text does not prove equal timing. Rate limits persist using PostgreSQL upsert and deliberate commits even when authentication later fails. Study which configured upstream/proxy IP is actually used. No OAuth/MFA/role system is implemented.

**Exercise:** draw signup, successful login, failed login, logout, recovery, and reset state transitions. Explain where the raw password/token exists and what remains in PostgreSQL. Trace two simultaneous reset submissions.

**Before proceeding:** Why does a readable CSRF token not replace the session cookie? How does reset revoke other devices? Why use different hashing approaches for passwords and random tokens? Why can a signed-in user still open the reset page?

## Module 9 — Household scoping and authorization

**Lessons:** 9.1 Derive scope from identity; 9.2 Protect reads and associations.

**Concepts:** tenant/household isolation, object-level authorization, scoped queries, defense in depth, foreign resource concealment, backend-created capability/context, trusted identifiers versus user-provided labels, cross-tenant foreign-key enforcement.

**Source:** `backend/app/core/security.py:68` (`authenticated`), `backend/app/api/dependencies.py:9` (`service`), `backend/app/services/household.py:41` (`__init__`), `:50` (`get`), `backend/app/models/tables.py:43` (`scoped_reference`); isolation cases in `test_household_integration.py:155`, `test_profile_alerts_integration.py:97`, `test_graph_integration.py:96`, `test_approvals_integration.py:323`.

**Problem and rationale:** documented: neither model nor ordinary browser request selects user/household scope. Authenticated owner determines it. Generic `get` includes scope and identifier and returns 404 for missing/foreign records.

**Alternatives/trade-offs:** accepting household ID then checking membership supports shared households but increases authorization surface; RLS can add enforcement but requires careful connection context; separate databases per tenant increase isolation and operational burden.

**Interactions/details:** inspect hand-written joins and direct `s.db` queries as well as `get`; a helper does not automatically scope every SQL statement. Staff short references are convenience identifiers, not credentials. One owner per household does not provide shared access. Avatar uses the authenticated user, not a requested user ID.

**Exercise:** list every API/model field carrying a UUID and identify who may choose it, how ownership is checked, and whether a composite constraint backs the association.

**Before proceeding:** Why is an unguessable UUID insufficient authorization? Can a valid staff reference from household A resolve in B? Which checks protect raw SQLAlchemy access outside `get`?

## Module 10 — Expenses, obligations, and payments

**Lessons:** 10.1 Create/replace monthly expenses; 10.2 Preserve original obligations; 10.3 Record payment and removal.

**Concepts:** upsert semantics, replacement versus increment, natural uniqueness key, current accounting month, optimistic version checks, pessimistic lock, original-value snapshots, soft removal, idempotent payment, audit before/after data, record IDs versus subcategory IDs.

**Source:** `backend/app/services/household.py:97` (`expenses`), `:120` (`set_expense`), `:167` (`remove_expense`), `:433` (`obligations`), `:453` (`pay`), `:63` (`audit`); `backend/app/api/household.py:68`, `:82`, `:241`, `:248`; `backend/app/services/catalog.py:14` (`seed_catalog`); `backend/tests/test_household_integration.py:39`, `:186`.

**Problem and rationale:** documented compatibility: ordinary expense form sets this month's amount; first creation of a utility expense creates an unpaid original obligation. Updating expense amount does not update that obligation. Payment records the original obligation amount and does not reduce chart spending.

**Alternatives/trade-offs:** always synchronizing obligations feels simpler but changes debts already recorded; using a separate per-purchase ledger changes monthly replacement semantics; partial payments need new data/model rules. Current payment is a bookkeeping marker, not a bank transfer.

**Interactions/details:** Household Help subcategories are rejected by `set_expense` in favor of staff salary. Existing updates need the exact version; creation expects no prior version. `recorded_on` is set at creation. Utility expense deletion removes the selected expense but soft-removes all still-unpaid, non-removed obligations for that subcategory across periods; paid ones remain. API requires `confirm_scope`. Payment returns already-paid before checking stale version, and a database unique constraint prevents a second payment association. No payment undo or partial payment exists.

**Exercise:** tabulate records after create utility 1000, replace with 1200, pay, retry payment, delete expense. Repeat deletion with unpaid obligations from two months. Predict spending and unpaid totals separately.

**Before proceeding:** Which identifier does PUT expense use? Why can expense and payable amounts disagree? What happens when a stale browser submits version 1 after another update? Why must deletion scope be explicit?

## Module 11 — Staff, attendance, advances, and history

**Lessons:** 11.1 Lasting identity and monthly employment; 11.2 Attendance snapshots; 11.3 Advances and calculated salary; 11.4 Deactivation and history.

**Concepts:** identity versus monthly record, normalized duplicate names, exact-name history reuse, domain validation reuse, employment dates, active flag, multi-month calendar editing, selected/saved/visited sets, snapshot concurrency control, preserving existing flags, all-time deductions, versioned advance edits, logical deactivation.

**Source:** `HouseholdService.staff:188`, `staff_creation_context:216`, `add_staff:256`, `update_salary:292`, `remove_staff:301`, `salary:316`, `attendance:346`, `set_attendance:353`, `advances:380`, `save_advance:399`, `remove_advance:426`; `backend/app/api/household.py:155` (`history`), `:168`/`:177` (attendance), `:192–226` (advance routes); `frontend/src/components/staff-details.tsx:14`, `:43` (`loadAttendance`), `:85` (`write`), `:103` (`attendance`), `:119` (`advance`); `test_household_integration.py:82`.

**Problem and rationale:** documented: one person can have monthly records and persistent attendance/advance/history links. Shared read-only creation validation keeps normal form and AI preview behavior aligned. Same-month reactivation reuses the existing monthly identity rather than violating uniqueness.

**Alternatives/trade-offs:** embedding staff in monthly blobs simplifies one-screen saves but fragments history; a settlement ledger would make advance consumption explicit but departs from compatibility; per-day version edits reduce snapshot payload size but complicate atomic multi-month confirmation.

**Interactions/details:** duplicate active person checks use role+trimmed casefolded name+current month; lasting identity reuse uses exact trimmed name/role, so understand the distinction. Creation adds salary obligation even when reusing identity/history. Salary update leaves original obligation unchanged. Attendance verifies submitted saved state for visited first-of-month periods, rejects dates outside them, removes unselected dates only there, and keeps existing deduction flags. Newly selected dates use `deduct_new`. No blanket future-date ban is invented. Advance edits retain original `given_on`; no settlement occurs on payment. Staff deactivation preserves identity and history but soft-removes linked obligations including paid ones. Generic reports use active monthly salaries; identity history can show inactive rows. There is no salary copy to the next month.

**Exercise:** use paper snapshots to simulate simultaneous calendar edits, two visited months, a non-deductible existing date, and three newly selected dates. Calculate a reused staff identity's salary with historical advances. Explain deletion/deactivation effects without deleting real records.

**Before proceeding:** When should a caller use `identity` versus monthly `id`? Can toggling `deduct_new` rewrite old flags? What makes a calendar stale? Why do all-time advances keep reducing future calculated salaries?

## Module 12 — Reports, charts, alerts, and query behavior

**Lessons:** 12.1 Aggregations; 12.2 Drilldowns and history; 12.3 Alerts and query costs.

**Concepts:** aggregate/projection, inclusion policy, group-by, denominators, missing versus zero records, range filters, annual/six-month/three-month windows, current-active versus historical populations, sorted slices, display percentages, alert deduplication/dismissal, read-side effects, N+1 queries and indexes.

**Source:** `HouseholdService.period_total:475`, `report:514`, `dashboard:535`, `refresh_alerts:568`, `chart_slices:634`; `backend/app/api/household.py:51` (`years`), `:262` (`annual`), `:275` (`attendance_trend`), `:301` (`dismiss`), `:318` (`category_details`); `frontend/src/components/charts.tsx:19` (`SpendingChart`), `:74` (`CategoryChart`), `:147` (`AbsenceChart`); `test_profile_alerts_integration.py:57`; parity register reporting decisions.

**Problem and rationale:** documented: ordinary expense+active base salary is spending; calculated net salary and payments are not substituted. Different reports preserve different historical inclusion rules. Alerts use period-effective employment/salary selection, a documented V2 defect correction.

**Alternatives/trade-offs:** shared SQL aggregate queries can reduce round trips; cached/materialized summaries improve reads but require invalidation; background alert generation avoids writes on reads but adds jobs/event ordering. Current direct calculation is easier to follow at household scale (inferred).

**Interactions/details:** `dashboard()` calls `refresh_alerts()`, takes a household lock, and may persist/delete operational alerts on a GET. “All GETs are pure” is false here. Alert dedupe uses exact text; dismissed matching text stays dismissed. Absence threshold counts all absences. Attendance trend is based on currently active staff for the requested role, keyed by name; investigate same-name identities and chart-key collisions before scaling. Category percentages exclude nonpositive slices; backend rounds shares to 0.1 and displayed shares need not sum to exactly 100. Query result limits in AI do not prove bounded SQL work in services. Indexes and repeated salary/report queries need measurement.

**Exercise:** reconcile dashboard total, category breakdown, detailed subtotal, annual point, unpaid buckets, and individual salary for one synthetic dataset. Explain each intentional difference. Sketch a query-count table for one dashboard load.

**Before proceeding:** Why can deactivation change a historical general report? Why can individual history still show the salary? Which GET can write? What does an empty chart mean versus a zero-valued recorded month?

## Module 13 — Frontend structure, React, and API transport

**Lessons:** 13.1 App Router and component boundaries; 13.2 State/effects; 13.3 Transport and errors; 13.4 Styling and types.

**Concepts:** file-system routes, layouts, server/client components, hydration, optional catch-all segments, navigation, hooks, state ownership, controlled inputs, effects/dependencies/cleanup, stale closures, derived state, callbacks/props, concurrent requests, loading/error states, runtime versus static typing, utility CSS, variants, icon/chart libraries.

**Source:** `frontend/src/app/layout.tsx:8` (`RootLayout`), `src/app/page.tsx`, `signup/page.tsx`, `forgot-password/page.tsx`, `reset-password/page.tsx`, `dashboard/[[...section]]/page.tsx:4` (`Page`); `src/components/workspace.tsx:41` (`Workspace`), `:76` (`load`), `:119` (`mutate`), `:176` (`saveExpense`); `src/lib/api.ts:9`, `src/lib/types.ts:1`, `:67` (`rupees`), `:73` (`monthLabel`); `src/lib/utils.ts:3` (`cn`), `src/components/ui/button.tsx:19` (`Button`); `next.config.ts`, `tsconfig.json`, `postcss.config.mjs`, `components.json`, `src/app/globals.css`, `next-env.d.ts`, `frontend/AGENTS.md`.

**Problem and rationale:** documented: Next App Router, strict TypeScript, same-origin proxy, reusable Tailwind/shadcn-compatible primitives. Observed: route shells delegate most application interaction to client components; this is not a Server Actions architecture. Inferred: a small common API helper centralizes error and retry behavior.

**Alternatives/trade-offs:** server-heavy rendering could reduce client fetches but requires different auth/data-refresh patterns; React Query/SWR could centralize caching/invalidation but add a dependency and policy; the large `Workspace` keeps flows together but increases coupling and review cost.

**Interactions/details:** `load` runs dashboard/catalog/expenses/staff/obligations/years in `Promise.all`; a single rejection prevents the batch state update. Auth redirect in client UI is user experience, not backend access control. `api` sends same-origin credentials/no-store; GET retries once, writes do not automatically retry. It handles non-JSON proxy errors. Financial nonces live in an in-memory map, not durable browser storage. Strict TypeScript is build-time protection; server validation remains necessary. `next-env.d.ts` is generated; installed Next docs and `frontend/AGENTS.md` must be consulted before future framework code changes.

**Exercise:** draw component/state ownership and trace the initial page load. List each dependency array and what triggers refetch. Explain how a server component can render a client component without moving secrets into the browser.

**Before proceeding:** What does `'use client'` change? What does `api<T>` guarantee? Why use `/api` instead of a hard-coded backend origin? What stale state remains after a successful write if refresh fails?

## Module 14 — Frontend workflows, presentation, and accessibility

**Lessons:** 14.1 Forms and navigation; 14.2 Staff calendar and profile; 14.3 Reports/charts; 14.4 Chat and approval cards.

**Concepts:** native form submission/Enter, dependent selects, input prefill, UUID/version transport, busy guards, saved versus refreshed state, dialog lifecycle, focus/keyboard/Escape, responsive sidebar/grid, overflow, accessible labels, semantic tables, progressive disclosure, object URLs, multipart uploads, user-visible evidence versus model prose.

**Source:** `src/components/auth-form.tsx:8`/`:25` (`AuthForm`/`submit`), `workspace.tsx:119` (`mutate`), `:145` (`selectCategory`), `:176` (`saveExpense`), `:869` (`Stat`), `:890` (`StaffTable`); `staff-details.tsx:14`; `profile-control.tsx:5` (`ProfileControl`), `:34` (`save`); `charts.tsx`; `chat-workspace.tsx:48` (`ChatWorkspace`), `:70` (`list`), `:76` (`open`), `:117` (`send`), `:149` (`decide`), `:173` (`resume`), `:192` (`loadOlder`), `:452` (`PreviewValues`), `:500` (`EvidenceTable`); `attendance-approval.tsx:22` (`AttendanceApproval`); `staff-creation-approval.tsx:4` (`StaffCreationApproval`); frontend tests and all three E2E files.

**Problem and rationale:** documented: users must see exact proposed changes, salary impacts, dates and not-applied status before approval. Ordinary and AI forms display server-calculated amounts. Observed: successful save followed by failed refresh gets explicit saved-but-refresh-failed feedback in `Workspace.mutate`.

**Alternatives/trade-offs:** optimistic finance updates feel faster but risk displaying unconfirmed/stale totals; a generic JSON preview is simple but harder to review safely; specialized cards improve clarity at the cost of more component/contracts to maintain.

**Interactions/details:** profile upload bypasses JSON helper with FormData so browser sets multipart boundary; object URLs need cleanup. Backend decodes allowed JPEG/PNG/WebP, caps 2 MiB and four megapixels, thumbnails to 512×512, converts/re-encodes WebP, rejecting decompression bombs. Do not trust MIME/extension alone. Chat submit keeps request UUID/content for retries; a pending approval blocks a new message. Approval sends only digest+boolean to its URL, never replacement actions. Cards preserve tiny INR2 pay, distinguish deductible/total absence counts, and show legacy-preview fallback rather than inventing historical values. Chart conversion to `Number` is presentation. Synthetic preview browser tests establish layout/zero writes, not real model or service behavior. Review focus management, screen-reader errors, color contrast, and async race behavior; passing a narrow UI test is not an accessibility audit.

**Exercise:** storyboard keyboard-only login, expense, calendar confirmation, profile upload, and AI approval at desktop and 390px width. For every displayed number, identify the backend field. Trace all error branches and distinguish saving from refreshing.

**Before proceeding:** Can rendering an approval card mutate finance? Why can “deductible” still display unchanged salary? Why must a preview never use today's balance as the historical before value? How is a malformed image contained?

## Module 15 — Concurrency, versions, retries, and receipts

**Lessons:** 15.1 Lost updates and locks; 15.2 Ordinary-request idempotency; 15.3 AI replay boundaries.

**Concepts:** concurrency/interleaving, pessimistic/optimistic concurrency, critical section, lock ordering, unique constraint as final guard, atomicity/durability, idempotency versus deduplication, request signature/digest, response loss, at-least-once delivery, replay-safe effects, retention and scope.

**Source:** `HouseholdService.lock:47`, `check_version:59`, `set_attendance:353`, `pay:453`; `backend/app/api/idempotency.py:14` (`WriteContext`), `:47` (`write_context`); `frontend/src/lib/api.ts:6–58` (`pendingWrites`, `api`); models `OperationReceipt`, `ActionReceipt`; `backend/tests/test_idempotency_integration.py:13`; `test_approvals_integration.py:429`; `frontend/tests/api.test.ts:35`, `:60`.

**Problem and rationale:** documented: a retry after unknown network outcome must not increment/create twice; stale users must not overwrite changes. A household lock serializes related mutations even before a monthly row exists. Version checks reject stale records; attendance compares an exact saved calendar snapshot.

**Alternatives/trade-offs:** finer locks improve throughput but require more complex lock ordering/new-row handling; serializable isolation needs retry policy; versioning alone does not dedupe a successfully committed request whose response was lost. Redis dedupe adds separate-store atomicity problems unless carefully designed.

**Interactions/details:** ordinary optional UUID `Idempotency-Key` binds household+method+path+query+raw body; byte-different but semantically equivalent JSON is a different hash. Existing matching receipt returns original result; changed request with same key gets 409. Mutation and receipt commit together. Frontend retains nonce after network/5xx failure, releases after success/definitive client rejection, clears on logout; refresh/browser restart loses the map. AI uses a separate message request UUID, proposal dedupe, approval receipt, and conversation advisory lock. No key means ordinary requests remain supported without receipt dedupe. Exactly-once financial effects here depend on these transaction/receipt paths; it is not a guarantee of exactly-once HTTP delivery or model calls.

**Exercise:** create timelines for two first creates, two versioned replacements, duplicate payment, lost response then retry, same key/different body, and graph crash after committed execution. Mark lock, validation, writes, commit, and response separately.

**Before proceeding:** Why need a version and receipt? Why lock a household before creating an absent row? Can a replay return an old result after later edits? What happens if refresh fails after the write succeeded?

## Module 16 — LLM foundations and closed tool contracts

**Lessons:** 16.1 Model messages/tool calls; 16.2 Read contracts; 16.3 Typed proposals and identity resolution.

**Concepts:** probabilistic generation, model versus agent, system/human/AI/tool messages, structured tool calls, schema validation, discriminated unions, prompt injection, ambiguity, trusted context versus untrusted records, deterministic evidence, token/context/cost budgets, provider errors, temperature versus determinism.

**Source:** `backend/app/agents/actions.py`: `SetExpense:12`, `IncrementExpense:18`, `RecordAbsence:24`, `RemoveAbsence:33`, `ClearAbsences:41`, `AddAdvance:54`, `PayObligation:63`, `UpdateSalary:68`, `AddStaff:74`, `ChangeSet:107`, `ToolChangeSet:154`, `ApprovalDecision:158`; `graph.py:32` (`ReadQuery`), `:60` (`accounting_month`), `:73` (`staff_reference`), `:77` (`resolve_tool_changes`), `:102` (`run_read`); `docs/AI.md`, `docs/LIVE-AI-VERIFICATION.md`.

**Problem and rationale:** documented: exactly two model tools, `read_household` and `prepare_changes`; no SQL, shell, external URL, user or household selection. Model arithmetic and remembered balances are not authoritative. Strict allowed operations give a smaller review surface than unrestricted execution.

**Alternatives/trade-offs:** text-only chat cannot reliably ground balances or make reviewable writes; arbitrary SQL tools are expressive but expand privacy/safety risks; fixed command parsers are predictable but less flexible in natural language; RAG/vector search would solve a different retrieval problem and is not implemented.

**Interactions/details:** reads support expenses/staff/salary/advances/unpaid/payments/compare/catalog; comparisons calculate differences/drivers on the backend. `absences_more_than=2` means >2, including non-deductible dates; legacy alias is accepted for checkpoint compatibility. Model-facing staff actions accept scoped short refs or valid legacy UUIDs; resolution produces UUID-only canonical actions before approval. References hash household+identity; unknown/colliding references are rejected. Field-level validation feedback omits rejected values. `set` replaces, `increment` adds; missing/ambiguous identity/date requires clarification. New staff needs name/role/salary, not an existing staff ID. One change set has 1–8 actions. Strict `approved` bool cannot be a string pretending to be true.

**Exercise:** write valid and invalid tool JSON for every action/read type. Distinguish schema-valid from domain-valid. Map user phrases “add 500,” “set to 500,” “clear November,” and “yes” to clarification/proposal/approval behavior.

**Before proceeding:** Why is temperature zero insufficient safety? Where does scope come from? Which read totals include salaries? Why do short references help model reliability without granting permission?

## Module 17 — LangGraph orchestration, persistence, and recovery

**Lessons:** 17.1 State/nodes/edges; 17.2 Tool loop and budgets; 17.3 Checkpoints/interrupt/resume; 17.4 Conversation API lifecycle.

**Concepts:** graph state machine, state reducers, `add_messages`, tool routing, START/END, bounded loops, monotonic deadlines, checkpoint/thread identity, interrupt replay semantics, `Command(resume=...)`, operational persistence, pagination cursors, provider failures, tracing privacy, advisory locks across workers.

**Source:** `backend/app/agents/graph.py:51` (`GraphState`), `:247` (`build_graph`) and nested `assistant`, `tool_node`, `approval_gate` plus final graph edge declarations; `checkpoints.py:12` (`conninfo`), `:24` (`saver`), `:30` (`workflow_lock`), module main setup; `backend/app/api/agent.py:25` (`ChatInput`), `:30` (`graph_config`), `:37` (`public_state`), `:63` (`status`), `:69` (`conversations`), `:82` (`start`), `:90` (`history`), `:131` (`chat`), `:199` (`decide`), `:246` (`resume`); `test_graph_integration.py:329`, `test_agent_routes_integration.py:167`.

**Problem and rationale:** documented: persistent read/prepare/interrupt/execute flow must survive requests, connection replacement, and interrupted completion. User-visible message history is separate from model checkpoint state. A conversation advisory lock spans domain commits, serializing writers across workers.

**Alternatives/trade-offs:** stateless requests simplify storage but lose recoverable pending workflows; an application-only state machine can work but must implement equivalent persistence/replay; a job queue could decouple long provider calls but requires status/cancel/retry semantics. Current synchronous requests have bounded calls, no token streaming or background queue.

**Interactions/details:** thread ID embeds server household+conversation. History is latest 100 with `(created_at,id)` cursor; conversation list caps at 50. Provider context separately keeps last 20 messages and 24,000 characters, trims initial non-human messages, and rejects oversize context. Default steps=8, output tokens=1500, provider timeout at most 20s, workflow deadline=45s checked between steps, recursion limit=24, compared periods<=12, read record display caps around 100, and 20 AI requests/user/15min. These do not impose a currency spend cap or hard wall-clock cancellation of an in-flight call. Tools retain bounded evidence; full DB query work may be larger than returned data.

Follow-ups with historical tool evidence force a fresh household read; refusal yields safe failure. Prompt guidance complements, rather than replaces, tool checks. `chat` persists user message before graph invocation, recognizes same request/content, and blocks another message while a workflow is pending. `resume` retries interrupted non-proposal work; approval resumption is deterministic with no provider call. Provider authentication failures are sanitized/actionable. LangSmith tracing is disabled around API graph runs. Dedicated saver connection uses `v3_agent` search path and explicit setup, not request-time DDL. Advisory locks require session-preserving PostgreSQL connections; transaction-pooling is unsuitable for that connection's lock lifecycle.

**Exercise:** draw state after initial read, second tool call, prepared proposal, interrupt, cancellation, approval, provider timeout, and resume. Label what is in `messages`, checkpoint values, approvals, receipts, and visible UI separately.

**Before proceeding:** What is rerun when an interrupted node resumes? Why must pre-interrupt work tolerate replay? Why are chat history and checkpoints separate? What does a pending graph prevent? Can a checkpoint and a financial commit fail independently?

## Module 18 — Approval previews and atomic execution

**Lessons:** 18.1 Bind a proposal; 18.2 Compute compound consequences; 18.3 Revalidate/execute; 18.4 Preserve legacy previews.

**Concepts:** human-in-the-loop authorization, canonical JSON, SHA-256 integrity binding, user/tenant/conversation scope, expiry/status machine, version/snapshot fingerprints, time-of-check/time-of-use, atomic batches, duplicate-target detection, historical display snapshots, durable receipt, cancel/no-op behavior.

**Source:** `backend/app/agents/approvals.py:28` (`canonical`), `:32` (`fingerprint`), `:36` (`ApprovalService`), `:40` (`preview`), `:280` (`compound_salary_preview`), `:366` (`prepare`), `:415` (`present`), `:427` (`legacy_display_comparisons`), `:497` (`execute`); `backend/app/api/agent.py:199`; nested `approval_gate` in `graph.py`; approval UI components; all `backend/tests/test_approvals_integration.py`.

**Problem and rationale:** documented: users approve exactly the stored actions/consequences, not a model-selected replacement on resume. Digest binds canonical action set, preview values, versions and request metadata. Thirty-minute expiration and locked revalidation reject changed circumstances. Execution uses the ordinary service and commits receipt with financial mutations/audit before graph completion.

**Alternatives/trade-offs:** conversational “yes” is ambiguous and does not bind exact changes; approving only action names omits amount/date/consequence changes; a cryptographic signature would provide different trust properties but still needs scope and state rechecks. Current digest is an integrity binding checked against trusted DB state, not an authentication credential or secret signature.

**Interactions/details:** prepare dedupes by server chat request ID and verifies actions match on retry. Already-paid-only requests produce no proposal. Distinct attendance days are independent targets; duplicate/opposing same-day edits and month-clear/day-edit overlap are rejected in either order. Full-set salary preview combines salary/attendance/advances before showing final result. Execution rechecks exact snapshot under household/approval locks before any writes, then applies successive attendance operations against current in-transaction saved state so earlier approved dates survive. Failure rolls back the batch through the surrounding session lifecycle. Receipt replay returns success without another mutation. Cancel/expired/stale status may persist operational data while finance remains unchanged.

Version 2 previews bind before/after comparisons. Legacy pending previews keep their original action-set/digest/revalidation shape; display-only enrichment uses bound historical snapshots, never current balances as past facts. Incomplete/inconsistent legacy data shows fallback. Examine `execute` ordering: matching receipt is checked before pending/cancel/expiry; a retry cannot reverse a completed execution. No partial execution guarantee is claimed for arbitrary external systems: current financial effects are local PostgreSQL bookkeeping.

**Exercise:** manually canonicalize a small proposal, identify every value whose change invalidates it, and draw stale/cancel/expired/executed transitions. Simulate the third action failing in a five-day batch. Explain a crash between receipt commit and checkpoint completion.

**Before proceeding:** Why bind previews as well as actions? Why recalculate under lock? How does replay avoid duplicate increments? Why must legacy display enrichment not mutate stored JSON? Can cancellation undo an already executed receipt?

## Module 19 — Detailed end-to-end walkthroughs

**Lessons:** 19.1 Normal expense; 19.2 AI increment; 19.3 Compare failure paths.

**Concepts:** vertical slice, causal tracing, transport versus domain state, transaction boundaries, authoritative readback, request/receipt correlation, operation success versus UI refresh success.

**Source:** follow the exact symbols below, modules 10/13/15/17/18, and `test_household_integration.py:39`, `test_idempotency_integration.py:13`, `test_agent_routes_integration.py:167`, `test_approvals_integration.py:270`.

**Problem and rationale:** documented shared-service design makes both entry points converge on the same finance/authorization rules. AI adds interpretation and exact approval, not another accounting implementation.

**Alternatives/trade-offs:** separate AI write code could reduce adapter work initially but duplicates rules and can drift; direct UI optimistic arithmetic shortens round trips but obscures authority. A separate command bus could standardize dispatch, with more abstraction than the present code.

### 19.1 Normal operation: create and replace an electricity expense

Assume an authenticated synthetic household, current household month `M`, a Utilities/Electricity subcategory `S`, and no expense for `S/M`.

1. `Workspace.load` obtains session-adjacent data through `/dashboard`, `/catalog`, `/expenses`, `/staff`, `/obligations`, `/reports/years`. Category/subcategory selection uses catalog UUIDs. `changeSub` prefills an existing amount when present.
2. User enters decimal text `"1000.00"`. `Workspace.saveExpense` locates any existing expense and calls `mutate('/expenses/'+S,'PUT',{amount,version})`. Missing creation version is omitted by JSON serialization.
3. `mutate` supplies `x-csrf-token`; `api` creates a UUID idempotency key for this financial request signature and sends JSON, same-origin cookies, and no-store. Browser supplies Origin. Next rewrite forwards `/api/expenses/S` to FastAPI.
4. Middleware enforces allowed host/origin and body limits. Pydantic validates UUID, amount and optional positive version. Authentication digests `hx_session`, checks expiry and session-bound CSRF, then derives user/household. Dependency `service` constructs `HouseholdService`, fixing household `scope`, local `today`, and first-of-month `period`.
5. `write_context` hashes method/path/query/raw body. `WriteContext.run` locks household, looks for a household-key receipt, and returns its saved result if identical. Different content under the same key is 409.
6. Household route `set_expense` delegates to `HouseholdService.set_expense(S,amount,version)`. It validates money, locks household, scoped-loads subcategory/category, rejects Household Help, and row-locks any current-month expense.
7. With no row and no supplied version, it creates `Expense(amount=1000,period=M,recorded_on=today)`, flushes to obtain ID/version, and creates the original Utilities `Obligation(amount=1000,period=M,subcategory_id=S)`. It adds `expense.set` audit data and returns expense ID/version.
8. `WriteContext` adds `OperationReceipt` with the response. Dependency completion commits expense, obligation, audit and receipt together. Exceptions roll back that transaction. The response is not evidence of a bank payment.
9. `api` releases its pending nonce on success. `mutate` reloads data. Dashboard/report spending includes 1000; obligations show 1000 unpaid. Dashboard refresh may also update operational alerts.
10. User replaces amount with `"1200.00"`, sending the saved version (normally 1). Under locks the service checks version, changes expense to 1200, increments version, and audits. The existing obligation remains 1000. Another browser's older version produces 409 instead of overwriting the replacement.
11. If the user marks the obligation paid, a separate versioned `/obligations/{id}/pay` request creates `Payment(1000)` and marks obligation paid. Spending remains 1200. Repeated payment returns already-paid, without a second payment row.

Failure branches: invalid CSRF/origin cannot reach financial mutation; foreign subcategory is 404; malformed amount fails validation; expense plus obligation creation failure rolls back together; lost response can be retried with the retained exact nonce; a successful save followed by reload failure gets saved-but-refresh-failed feedback. An idempotent replay returns the old operation result, so refresh is still needed to obtain current state.

### 19.2 AI operation: “Add INR500 to this month's electricity expense”

Assume the current expense is now 1200, version 2. The original obligation remains 1000. This example is an increment, not replacement.

1. `ChatWorkspace` queries `/ai/status` and conversations. It creates/opens a scoped conversation, preserving user-visible messages and any pending approval. No provider key is sent to the browser.
2. `send` creates a request UUID and posts `{request_id,content}` with CSRF to `/api/ai/conversations/{id}/messages`. A failed exact retry reuses UUID/content. Normal middleware/auth applies. `chat` rate-limits, checks conversation scope, acquires conversation advisory lock, disables tracing, opens saver, and constructs household-bound thread config.
3. The API checks checkpoint/request history to avoid a duplicate user turn and refuses a new message while another workflow is pending. It persists the user `Message` before invoking the graph, allowing recovery if a later provider call fails.
4. `build_graph.assistant` gives the provider bounded context plus date/timezone/rules and only two tool schemas. The model uses `read_household` for scoped current expenses/catalog to resolve exact Electricity ID and amount. Required fresh-read behavior prevents treating old tool results as current facts. If intent or subcategory is ambiguous, the assistant must clarify.
5. `run_read` returns server amounts, currency, total/subtotal and bounded records. The model proposes `prepare_changes` with one `increment_expense` action, `subcategory_id=S`, `amount="500.00"`. It cannot pass a household ID or execute SQL.
6. `tool_node` validates/resolves the `ToolChangeSet` into canonical `ChangeSet` and calls `ApprovalService.prepare` with chat request identity. `preview` reads current expense/version and calculates 1200+500=1700 in Decimal. It records before ID/amount/version, after amount, month, and warning that existing obligations retain original values.
7. `prepare` persists the user/household/conversation-bound approval, canonical action set with `preview_version=2` and request metadata, SHA-256 digest and 30-minute expiry. Tool-node operational persistence/checkpointing makes the proposal resumable. **Expense is still 1200; obligation is still 1000; no payment exists because of this proposal.**
8. Graph routes tools→approval. `interrupt(proposal)` suspends; `public_state` returns review text, approval and evidence. UI renders proposed before/after values. User typing “yes” does not execute it; the explicit approval control is required.
9. Approve posts only `{digest,approved:true}` to `/api/ai/approvals/{approval_id}`. `decide` scope/user/digest-checks before resuming, holds conversation lock and rebuilds graph from persistent checkpoint. `Command(resume=...)` enters the deterministic approval path; no further provider call is required.
10. `ApprovalService.execute` locks household and approval, verifies actor/digest/stored action-set fingerprint, and checks existing receipt. For a fresh pending approval it checks decision/expiry, reconstructs typed actions, recomputes preview under lock, and compares exact bound state. If expense changed from version 2, the proposal becomes stale and makes no proposed financial write.
11. With unchanged state, execute calls the same `HouseholdService.set_expense(S,1700,2)`. It changes expense to 1700/version 3, keeps original obligation at 1000, and writes normal finance audit. It adds unique `ActionReceipt`, marks approval executed, adds AI execution audit, and commits before graph completes.
12. Graph emits verified completion/outcome and checkpoint; API persists assistant message. `ChatWorkspace.decide` reloads conversation and calls parent `onChanged` to refresh ordinary finance UI. Replayed approval returns stored receipt and cannot add another 500, even if graph completion had previously failed.

Cancel stops proposed writes. Expired or stale proposals require fresh review. Already-paid conditional payment requests can produce no proposal. Provider failure before approval may leave user messages/checkpoints but cannot authorize finance. A compound action set follows the same preview/revalidate/atomic execution path; limits and target-conflict rules still apply.

### 19.3 Failure-analysis exercise and progression gate

Create a sequence diagram for each walkthrough with browser, Next, middleware, route, service, PostgreSQL, graph, provider, and human. Mark each commit and possible retry. Then explain failure at: response lost after normal commit; provider timeout after persisted message; foreign conversation; forged digest; concurrent expense update before approve; action three fails; checkpoint save fails after financial receipt commit; refresh fails after success.

**Before proceeding:** Which exact durable artifact proves an AI financial execution? Which writes are allowed before approval? Which operation returns a prior result? Why are checkpoint persistence and domain commits separate? Can you trace both paths without consulting this document?

## Module 20 — Testing and quality evidence

**Lessons:** 20.1 Pure and schema tests; 20.2 PostgreSQL integration/concurrency; 20.3 UI/browser tests; 20.4 Live model evaluation and evidence limits.

**Concepts:** unit/integration/E2E boundaries, fixtures, dependency overrides, deterministic fakes, mock versus real dependency, assertions on state versus prose, parameterization, failure injection, rollback tests, concurrency tests, schema isolation/cleanup, migration drift, typechecking/lint/build, skipped tests, reproducibility, test coverage versus certification.

**Source and test map:**

| Area | Source to inspect | What it establishes |
|---|---|---|
| Pure finance | `backend/tests/test_finance.py` | Rounding, leap years, zero/empty average, ages, strict threshold, unsafe money |
| Model shape | `test_models.py` | PostgreSQL DDL compilation, precision and scoped constraints |
| Test DB lifecycle | `conftest.py:17` (`postgres`) | Local-only URL, generated test schema, metadata create, DI override, cleanup |
| Auth/security | `test_auth_integration.py`, `test_security_config.py` | Sessions/recovery/CSRF/origin/isolation/redaction/config/body limits |
| Finance | `test_household_integration.py`, `test_idempotency_integration.py` | Original obligations, attendance/advances, history, broad removal, receipt behavior |
| Profile/alerts | `test_profile_alerts_integration.py` | Image normalization/scope, effective salary alerts, dismissal, history privacy |
| Approval | `test_approvals_integration.py` | Exact binding, cancel/stale, compound outcomes/rollback, concurrent replay, legacy previews, staff creation, five-day batches |
| Graph | `test_graph_integration.py` | Real services/saver with fake model, tool constraints, budgets, read totals, identity repair, resume |
| Graph HTTP | `test_agent_routes_integration.py` | Request retry/resume/provider failure and fresh attendance follow-ups |
| Import/demo | `test_migration_integration.py`, `test_demo_integration.py` | Read-only source, reconciliation, legacy upgrade, no overwrite, connected demo |
| Optional paid | `test_live_agent.py:37` (`Budget`), `:64` (`test_live_synthetic_agent_workflows`) | Sampled real-provider behavior with explicit opt-in and bounded usage |
| Frontend | `frontend/tests/api.test.ts`, `auth.test.tsx`, `chat.test.tsx`, `attendance-approval.test.tsx`, `staff-creation-approval.test.tsx` | Transport/nonces, submit/errors, separate approval, display contracts/fallback |
| Browser | `frontend/e2e/household.spec.ts`, `demo.spec.ts`, `approval-preview.spec.ts` | Core finance/navigation, seeded history/profile, synthetic intercepted desktop/mobile previews |
| Developer tooling | `scripts/tests/dev.test.mjs` | Platform Python paths, quoting, occupied ports, child failures |

**Problem and rationale:** documented: real PostgreSQL is mandatory for DB integration; SQLite substitutes cannot prove composite constraints, JSONB, locking or saver behavior. Fake models make workflow tests reproducible and free of provider calls; they do not prove natural-language reliability.

**Alternatives/trade-offs:** all E2E tests are slower and harder to diagnose; all mocks hide integration failures; live-only tests are costly/nondeterministic and poor as the main regression gate. Metadata-created schemas need separate migration verification.

**Interactions/details:** inspect `backend/pyproject.toml`, `frontend/vitest.config.ts`, `tests/setup.ts`, `playwright.config.ts`, CI and README check commands. Missing `TEST_DATABASE_URL` skips integration tests; a green small run may mean no database tests executed. Fixture refuses non-loopback hosts and drops only its generated UUID schema. Saver tests require their own checkpoint isolation; inspect setup/cleanup rather than assuming the normal fixture covers every connection. Playwright runs one worker, retains failure traces, and uses 90s test/15s expect budgets. Preview interception proves UI presentation without real backend calculations. Live verification document combines initial and targeted reruns, including failed earlier assertions; do not describe it as one final universal pass.

**Exercise:** choose one invariant from each module and identify the most meaningful existing assertion and a missing boundary case. Build a verification matrix: test command, dependency, side effects, evidence, limitation. Later, only on a disposable setup, run the narrow appropriate checks before broader suites.

**Before proceeding:** What can pass while migrations are broken? What can pass while real model interpretation is wrong? How do tests prove no pre-approval writes? How is rollback failure injected? What is explicitly skipped?

## Module 21 — Migration and synthetic demo data

**Lessons:** 21.1 Understand V2 source; 21.2 Review/apply/reconcile; 21.3 Generate safe connected examples.

**Concepts:** ETL, read-only SQLite snapshot, deterministic UUIDv5 mapping, validation before transformation, data lineage/digest, orphan/duplicate detection, decimal conversion, timestamp fidelity, reconciliation, all-or-nothing import, destination safeguards, password migration, synthetic fixtures, rollback versus reverse migration.

**Source:** `backend/app/migrate_v2.py:39` (`mapped`), `:43` (`month`), `:50` (`timestamp`), `:55` (`read_source`), `:71` (`review`), `:182` (`decode_avatar`), `:199` (`apply_import`), `:397` (`main`); `backend/app/seed_demo.py:20` (`seed`); `docs/MIGRATION.md`, `DEMO.md`; migration/demo tests. Historical references: V2 `server/database.mjs`, `migrations/0001_households.sql`, `public/domain.js`, `SPECIFICATION.md`; `docs/V2-AS-BUILT.md` summarizes the prior system.

**Problem and rationale:** documented: V2 must remain unchanged; dry-run is default; import must not invent dates, silently merge identities/salary rows, settle advances, or overwrite accounts. Source SQLite is `mode=ro`/query-only. Migration moves whole-JSON household records into normalized PostgreSQL rows and upgrades credentials at later login.

**Alternatives/trade-offs:** dual writes/incremental sync enable gradual cutover but require conflict resolution; forced resets simplify legacy password support but disrupt access and need usable recovery; a one-off permissive script is shorter but loses auditability and safe re-execution boundaries.

**Interactions/details:** apply is explicit and restricted to loopback destination database ending `_v3`; existing destination accounts are refused. Source IDs map deterministically; audit JSON stores source mapping/digest, not separate import tables. Reconcile per-period spending and unpaid totals before commit; all users in batch share transaction. Sessions/reset/local mailbox do not migrate. Unknown catalog entries can be preserved; missing paid timestamps or duplicate monthly identities need reconciliation. Reports omit raw records/password hashes/email but aggregate financial data remains private. Real-source dry-run evidence is not actual import. No automatic batch deletion/reverse-import tool exists. Demo seeds connected history into a new synthetic account and refuses overwrite.

**Exercise:** draw one V2 JSON record mapped to V3 tables, including staff/month/attendance/advance/obligation. List validation failures requiring a human decision. Design a reconciliation table and a source-unchanged proof without opening real private data.

**Before proceeding:** Why isn't UUIDv5 mapping permission to rerun over V3 edits? What cannot be reconstructed? How does legacy login get Argon2 without plaintext during import? Why is “go back to unchanged V2” different from deleting an import?

## Module 22 — Local development and process supervision

**Lessons:** 22.1 Package/runtime/env setup; 22.2 Startup/readiness; 22.3 Reload/shutdown across platforms.

**Concepts:** dependency isolation/reproducible installs, Python compatibility, platform paths, shell quoting, cwd, environment precedence/caching, loopback port bindings, container image/volume/healthcheck, readiness versus process existence, supervisor/child trees, reload workers, signals, cancellation, graceful cleanup.

**Source:** root `package.json:1`, `scripts/dev.mjs:1`, `dev-utils.mjs:7` (`pythonPath`), `:17` (`requireFile`), `:25` (`shellQuote`), `:37` (`ensurePortAvailable`), `:51` (`run`); `scripts/python.mjs`, `scripts/run_backend.py:32` (`start`), `:41` (`stop`), `:46` (`stop_worker`); `compose.yaml:1`; `backend/app/core/config.py:12` (`Settings`), `:75` (`settings`); `.env.example`, `.gitignore`, all manifests/lockfiles, README startup/troubleshooting.

**Problem and rationale:** documented: reuse existing compatible backend environment; no automatic Python download, dependency install, migration, seed, secret overwrite, or unrelated process termination during daily startup. Start Docker dependencies then native hot reload servers and verify the actual configured DB, not just the container.

**Alternatives/trade-offs:** fully containerized apps improve consistency but change reload/debug experience; multiple terminals are simple but leave manual lifecycle coordination; auto-install/migrate is convenient but adds unexpected state changes; choosing arbitrary free ports hides misconfigured proxy/origin assumptions.

**Interactions/details:** Node>=22; Python >=3.12,<3.14; installed package lockfiles pin resolution, manifest ranges are not exact installed versions. Settings read sibling V2 private env then V3 env, with process env overriding; cached settings need restart to pick up changes. Blank V3 provider value can override configured fallback. Do not expose keys via `NEXT_PUBLIC_`. Compose uses PostgreSQL17 host5433→container5432 and Mailpit1025/8025 on loopback; persistent named volume survives ordinary stop. Launcher checks ports3000/8000 and .env/dependencies, waits up to90s for Compose, verifies `SELECT 1`, then concurrently starts both servers; either child exit stops the other. Windows uses a no-window owned WatchFiles worker to avoid Uvicorn console-wide reload signal effects; Unix uses normal Uvicorn reload. Ctrl+C leaves Docker services/data. Stopping services is not removing the volume. V3 `.bat` tabs are stale historical references.

**Exercise:** explain the launcher line by line, including cancellation during startup, quoted paths with spaces, child nonzero exit, and reload cleanup. Draw which resources remain after Ctrl+C versus services stop. Read tests before attempting process experiments.

**Before proceeding:** Why can healthy Compose still fail startup? What reads `.env`? Why does restart matter? Why not kill whoever owns port8000? What operation would destroy the named database volume?

## Module 23 — CI, deployment, operations, and privacy

**Lessons:** 23.1 Local checks to CI; 23.2 Production configuration/release; 23.3 Backups/observability/retention; 23.4 Threat and scaling review.

**Concepts:** CI versus CD, jobs/service containers/matrices, least workflow permissions, dependency lock installs, build artifact, migration release step, TLS/reverse proxy, allowed Host/Origin, secret injection, database roles/connection budgets, liveness/readiness, logging/redaction, backups/restores/RPO/RTO, retention, personal financial data, provider data exposure, performance/load and independent review.

**Source:** `.github/workflows/ci.yml:1` (development-tooling/backend/frontend/end-to-end jobs), `docs/OPERATIONS.md`, `docs/READINESS.md`, `docs/LIVE-AI-VERIFICATION.md`, `backend/app/core/config.py:43` (`postgres_only`), `:49` (`validate_deployment`), `backend/app/main.py:24` (`security_boundary`), `:45` (`validation_error`), `:63`/`:68` (health/ready), `core/body_limit.py`, `api/profile.py:21` (`upload`), `agents/checkpoints.py:30`, `api/auth.py:95`, `.gitignore`, lockfiles.

**Problem and rationale:** documented: a build is not production approval. Development Compose credentials/Mailpit/supervisor are not public hosting configuration. Backend-only secrets, sanitized errors, no-access-log server command and disabled graph tracing reduce leakage. Checkpoint/chat/audit data is sensitive alongside finance.

**Alternatives/trade-offs:** managed database/identity/secret services reduce operations but introduce provider dependency/cost; richer request traces improve diagnosis but can leak prompts/SQL/token values; queues/outbox improve SMTP reliability but add delivery state; RLS, monitoring, scheduled retention and tested backups can strengthen operations but are not present merely because docs recommend them.

**Interactions/details:** CI includes three-OS tooling tests; real PostgreSQL backend lint/format/Alembic/test job; frontend unit/type/build job; E2E build/servers/readiness/browser job. Workflow presence does not prove remote CI ran. Production validation rejects insecure cookie/HTTP-origin/default-password/unsafe-host settings, but does not provision TLS, roles, backups or correct SMTP. SMTP STARTTLS outside development is synchronous; uniform recovery response can hide delivery failure. Database session pools, saver connections and advisory-lock connections all count toward DB capacity. The checked workflow deadline is not a strict cancellation of in-flight work. Preserve official saver schema in backup/restore planning. There is no automated cleanup scheduler, backup scheduler, distributed job queue, external monitoring, shared-role system, automatic recurrence/settlement, or streaming UI.

**Exercise:** draft a release checklist that separates implemented checks, manual procedures, and missing infrastructure. Design a restore rehearsal into a new disposable database, including checkpoints/receipts. Build a threat table with entry point, trust boundary, current control, test evidence, and review question. Estimate dashboard query and AI connection costs before proposing scale changes.

**Before proceeding:** Why can production Settings validation pass while deployment is unsafe/unavailable? What does `/ready` omit? Which sensitive data leaves for OpenAI? What must survive a restore to preserve replay safety? What evidence is still needed for public use?

## Module 24 — Rebuild plan and architecture defense

**Lessons:** 24.1 Specify invariants; 24.2 Plan incremental reconstruction; 24.3 Explain trade-offs with evidence.

**Concepts:** vertical slices, acceptance criteria, dependency ordering, contract compatibility, invariant-based design, architecture decision records, reversible choices, migration safety, measurable quality, uncertainty and technical debt.

**Source:** all module entry points; use requirements/parity for intended behavior, source for observed mechanics, tests for executable assertions, PROGRESS/live verification for historical evidence, READINESS/OPERATIONS for remaining gates. No new application implementation is requested by this roadmap.

**Problem and rationale:** the goal is independent reconstruction and explanation, not memorizing code. Documented decisions are defensible only if you can explain the business invariants and point to enforcement. Inferred reasons should remain labeled as inference even if persuasive.

**Alternatives/trade-offs:** compare current layered monolith with Next-only API, async Python, dedicated repositories, query caching, event-sourced accounting, RLS, job queues/outbox, integer-money representation, hosted identity, and fixed command parsing. Assess each against concrete semantics, complexity, privacy, failure recovery, cost and scale; do not call a different stack universally better.

**Interactions/details:** preserve the distinction between business policy and framework choice. Changing advance scope, obligations, history inclusion, payment semantics, or automatic rollover is product work, not a neutral refactor. Approval integrity and replay protection must survive UI/model/persistence changes.

**Exercise:** produce a separate rebuild specification in this order: pure finance rules → normalized constraints/migrations → scoped transaction/service layer → sessions/recovery → ordinary expense/payment vertical slice → staff/calendar/advances → reports/profile/alerts → frontend transport and workflows → ordinary receipts → read-only tool graph → previews/interrupt/receipts → failure/concurrency regressions → importer/demo → CI/release/restore plan. For each stage list acceptance tests and what must remain impossible. Later implement in a separate project only when ready; keep this application unchanged.

**Graduation questions:** Can you rebuild a small vertical slice without copying? Can you explain every table and major function's caller/callee? Can you derive salary/report results by hand? Can you prove household isolation, no pre-approval finance writes, atomic failure and replay safety? Can you distinguish model quality from workflow safety? Can you describe what is documented, inferred, untested, and not implemented without overstating certainty?

## Complete source coverage checklist

Use this inventory to catch files that do not warrant their own lesson. Read all authored contents within each listed group as you reach its module; reading entry-point references alone is not complete codebase study.

| Repository group | Module ownership |
|---|---|
| `README.md`, `PROGRESS.md`, `DEMO.md`, all existing `docs/*.md` | 1, 3, 19–24; original/spec/parity documents explain compatibility, HTTP/AI explain contracts, readiness/progress qualify claims |
| `backend/app/__init__.py`, `models/__init__.py` | 2, 5–6: package entry/export behavior |
| `backend/app/core/{config,db,security,body_limit}.py` | 6–9, 22–23 |
| `backend/app/models/tables.py` | 5; all model classes, mixins, constraints and defaults |
| `backend/app/schemas/{auth,household}.py` | 4, 7–8, 11 |
| `backend/app/services/{finance,catalog,household,rate_limit}.py` | 4, 8–12, 15; include serialization, month shift, slice helpers |
| `backend/app/api/{auth,dependencies,household,idempotency,profile,agent}.py`, `main.py` | 7–19; every route, dependency and handler |
| `backend/app/agents/{actions,graph,approvals,checkpoints}.py` | 16–18; every action type and nested graph function |
| `backend/app/{migrate_v2,seed_demo}.py` | 21 |
| `backend/alembic.ini`, `alembic/env.py`, `script.py.mako`, both `versions/*.py` | 6, 21, 23; include downgrade behavior without executing it on occupied data |
| `backend/pyproject.toml`, `backend/uv.lock` | 2, 20, 22–23: supported Python, direct/transitive dependencies, dev groups, pytest/Ruff configuration |
| All `backend/tests/*.py` | 20 plus each owning domain module |
| All `frontend/src/app` routes/layout/CSS | 13–14; route shells and catch-all validation included |
| All `frontend/src/components/*.tsx`, `ui/button.tsx` | 13–14, 18; component contracts, handlers, JSX, accessibility and empty/error states |
| `frontend/src/lib/{api,types,utils}.ts` | 13–15 |
| `frontend/{package.json,package-lock.json,next.config.ts,tsconfig.json,next-env.d.ts,postcss.config.mjs,components.json,AGENTS.md}` | 13, 22; generated types versus authored config and installed framework guidance |
| `frontend/{vitest.config.ts,playwright.config.ts}`, all `tests/*`, all `e2e/*` | 20 |
| Root `package.json`, `package-lock.json`; `scripts/{dev,dev-utils,python}.mjs`, `run_backend.py`, `scripts/tests/dev.test.mjs` | 2, 22 |
| `compose.yaml`, `.env.example`, `.gitignore`, `.github/workflows/ci.yml` | 22–23; inspect ignore rules as protection, not permission to publish private artifacts |
| Sibling `../home-expense/`, workspace `../PROGRESS.md` | Historical reference in 1/21; generated V2 `build/` mirrors and QA artifacts are context, not V3 runtime modules |

Review questions for a later engineering deep dive: query amplification in reports/staff reads; whether returned row caps imply bounded database work; advisory-lock connection/timeout/pooling behavior; cleanup/retention of receipts/sessions/checkpoints; SMTP transaction/delivery reliability; early middleware error headers; async UI response races; consistent saved-but-refresh-failed feedback across components; chart identity keys; independent accessibility/security/load/restore evidence. These are investigation prompts, not findings from a new security audit.

## Best starting lesson and first source files

Start with **lesson 1.1: “What exactly is an expense, a salary, an obligation, and a payment?”** You need these distinctions before framework details will make sense. First produce a one-page glossary and work through the utility 1000→1200→paid1000 example without code.

Then inspect these files in order:

1. [PARITY-AND-RISKS.md](PARITY-AND-RISKS.md): business decisions, especially advances, obligations, removal, historical reporting and no recurrence.
2. [services/finance.py](../backend/app/services/finance.py), beginning at `money` (line 12), then `calculate_salary` (34): the smallest self-contained authoritative rules.
3. [tests/test_finance.py](../backend/tests/test_finance.py): worked boundary examples and expected results.
4. [models/tables.py](../backend/app/models/tables.py), beginning with `Expense` (104), then `Staff`/`StaffMonth`, `Obligation`/`Payment`: how product concepts become durable records.
5. [services/household.py](../backend/app/services/household.py), beginning with constructor (41), scope helper (50), and `set_expense` (120): how rules, tenancy and persistence meet.
6. [api/household.py](../backend/app/api/household.py), `set_expense` (68), then [workspace.tsx](../frontend/src/components/workspace.tsx), `saveExpense` (176), and [api.ts](../frontend/src/lib/api.ts), `api` (9): trace the first complete normal vertical slice.

Use modules 1–9 to fill prerequisites before expecting to explain every line of that slice. Leave LangGraph until you can explain ordinary financial mutations, scope, transaction boundaries and replay behavior; the graph builds directly on those mechanisms.
