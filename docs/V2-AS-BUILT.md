# Home Expense Calculator v2 — implementation and audit specification

**Document date:** 8 November 2026  
**Application version:** `2.0.0` in `package.json`  
**Status:** local application; not approved for public hosting  
**Scope:** the source in this folder, its local SQLite database design, bundled UI, demo generator, and available verification evidence.

## 1. How to use this document

This is an **as-built specification**, not a statement that every original requirement is satisfied or that an independent security audit has been completed. It describes what the code currently does. Sections 16–18 identify differences, limitations, and review priorities. A passing test is evidence for the assertion it checks, not proof of all behavior in a feature.

The original input was the user's “Home Expense Calculator — Business and Feature Specification,” sections 1–14. The subsequent instruction to build and run locally without deployment superseded the initial hosting approach. The current source uses local email/password authentication and SQLite; it does not use the earlier ChatGPT-authentication or Worker deployment implementation.

Review authoritative source files alongside this document. Relative links below refer to files in this repository. `public/` and `server/` are the editable source; `build/` is a generated copy and can become stale.

### Review entry points

| Concern | Primary source |
| --- | --- |
| Runtime, HTTP routing, sessions, passwords, recovery | [server/index.mjs](server/index.mjs) |
| Server-only environment loading | [server/env.mjs](server/env.mjs), `.env.example` (blank template); private `.env` is excluded from Git and audit artifacts |
| Household request validation and revision handling | [server/household.mjs](server/household.mjs) |
| SQLite initialization | [server/database.mjs](server/database.mjs) |
| SQL schema | [migrations/0001_households.sql](migrations/0001_households.sql) |
| Business calculations and attendance/alert transformations | [public/domain.js](public/domain.js) |
| Authenticated screens and user operations | [public/app.js](public/app.js) |
| Login/signup/recovery/local-mail screens | [public/auth.js](public/auth.js) |
| Styles and breakpoints | [public/style.css](public/style.css) |
| Demo history generation and account creation | [public/demo-data.js](public/demo-data.js), [scripts/seed-demo.mjs](scripts/seed-demo.mjs) |
| Commands and supported Node version | [package.json](package.json) |
| Local packaging | [scripts/build-local.mjs](scripts/build-local.mjs) |
| Automated checks | [tests](tests), [scripts/browser-check.mjs](scripts/browser-check.mjs) |

## 2. Product scope

The application is a personal household cost tracker, with one account-holder role. Each account owns its expenses, staff history, attendance, advances, obligations, alerts, and avatar. There are no staff logins, shared-household memberships, administrators, or role permissions.

It tracks **monthly amounts per subcategory**, rather than individual purchases. Household help salaries are costs. A payment obligation is distinct from an expense, and a staff member's remaining salary is distinct from both their base salary and original payment obligation.

Included workflows:

- Email/password signup, login, logout, persistent sessions, recovery-link generation and password reset.
- Current-month ordinary expense entry/update/removal and utility obligation creation.
- Household staff creation, salary updates, monthly deactivation, lasting identities, attendance and advances.
- Current totals, a three-month qualifying-record average, six-month spending charts, category/role drilldowns and attendance trend.
- Persistent spending/absence alerts and dismissal.
- Unpaid obligations, aging buckets, marking paid and yearly historical reports.
- Profile-image upload/removal, responsive navigation, optional demo data and empty states.

Explicitly absent: budgets, income, bank connections, transaction imports, CSV/PDF exports, currency conversion, sharing, staff self-service, automatic payroll, tax calculation, scheduled recurrence, advance settlement, notification delivery, category CRUD, partial payments, payment undo and a payment-history screen.

## 3. Technology and dependencies

| Layer | Implementation |
| --- | --- |
| Frontend | Plain HTML, CSS and JavaScript ES modules; browser DOM APIs; no React/Vue/Angular |
| Client routing | History API, `pushState`, `replaceState`, `popstate` |
| Rendering | HTML template strings, `innerHTML`, explicit text escaping, DOM event handlers |
| Forms and transport | Native form validation, `FormData`, `fetch`, JSON |
| Backend | Node.js `node:http`; Web `Request`/`Response`; ES modules |
| Database | Built-in `node:sqlite`, `DatabaseSync`; SQLite file with WAL and foreign keys enabled |
| Passwords/tokens | `node:crypto`: scrypt, random bytes, UUIDs, SHA-256, timing-safe comparison |
| Charts | CSS bars, conic-gradient doughnuts, SVG polylines/circles; no chart library |
| Images | Browser `FileReader`, base64 data URL stored in household JSON |
| Unit/integration checks | `node:test`, `node:assert/strict`, child processes and temporary databases |
| Browser QA | Optional Playwright/Chromium, supplied separately; not a declared dependency |
| Packaging | Node filesystem copy operations; no transpilation, bundler or minification |
| Fonts | Google Fonts CSS import: DM Sans and Manrope, with system fallbacks |

`package.json` declares **no runtime or development npm dependencies** and requires Node `>=22.13.0`. The inspected Windows runtime is Node **22.15.0**, using SQLite **3.49.1**. That Node release prints an experimental warning for `node:sqlite`. Runtime versions on other machines may differ.

No ORM, SMTP provider, Supabase client, external auth provider, service worker, analytics SDK, AI API, container, CI workflow or cloud database is required. The Google Fonts requests are an external presentation dependency; they are not needed for local data storage or calculations. No third-party dependency lockfile is present because no packages are declared.

## 4. Architecture and lifecycle

```text
Browser
  public/index.html -> app.js -> domain.js -> demo-data.js
                           -> auth.js when appropriate
        |
        | same-origin fetch, JSON, HttpOnly session cookie
        v
Node HTTP server: server/index.mjs, bound to 127.0.0.1
        |
        +-- authentication/session/recovery SQL
        +-- server/household.mjs: validate entire household and revision
        +-- allowlisted static files and HTML routes
        v
SQLite: data/household.sqlite
  accounts | sessions | recovery | mail | households
```

1. Server startup creates the database directory, opens SQLite, enables WAL/foreign keys and executes the idempotent schema SQL.
2. A page request receives the same HTML shell for a recognized route.
3. The browser checks `/api/session`; unauthenticated dashboard visitors have their URL changed to `/` and see the login form.
4. Authenticated initialization loads the complete household, evaluates alerts and writes a new revision if alerts changed.
5. Navigation and chart selections generally operate on already-loaded browser state. They do not fetch individual report ranges.
6. A mutation clones the previous state, applies the browser transformation, recalculates alerts, and sends the entire household plus its revision to the server.
7. The server derives the owner from the session, validates the payload and performs a conditional insert/update. Success increments the revision.
8. The client rerenders after save. A failed save restores the previous household state. A conflict attempts to reload the latest household; the user's mutation must be retried.

The browser holds financial data in memory, not `localStorage` or IndexedDB. Durable persistence is server-side SQLite. There is no background refresh, WebSocket, cross-tab broadcast or offline write queue.

## 5. Files and operations

```text
home-expense/
  package.json                 npm commands and runtime requirement
  start.bat                    Windows launcher
  README.md                    local startup and backup instructions
  DEMO.md                      demo credentials and walkthrough
  SPECIFICATION.md             this document
  public/
    index.html                 shell, loading area, toast, dialog
    app.js                     screens, routing, event binding, mutations
    auth.js                    account and local-mail screens
    domain.js                  catalog, totals, salary, aging, alerts
    demo-data.js               generated 18-month household
    style.css                  layout, typography and responsive rules
  server/
    index.mjs                  server, auth, API/static routing
    database.mjs               SQLite setup
    household.mjs              household validation and API
  migrations/0001_households.sql
  scripts/
    build-local.mjs            copy source into build/
    seed-demo.mjs              create demo account without overwriting
    browser-check.mjs          optional browser workflow verification
  tests/                       Node test suite
  data/                        local database, ignored by Git
  build/                       generated runnable copy, ignored by Git
  qa/                          browser screenshots and audit evidence
```

### Commands

Run from the project folder:

```powershell
node server/index.mjs
# Equivalent on Windows:
npm.cmd start

npm.cmd test
npm.cmd run seed:demo
npm.cmd run build
```

`dev` and `start` run the same server; there is no hot reload. Restart after backend edits; reload the browser after frontend edits. `start.bat` changes to its own directory, runs Node and pauses after exit. It does not install Node or launch a browser.

Default URL: `http://localhost:4173`. The bind address is `127.0.0.1`, not a LAN/public interface. `localhost` and `127.0.0.1` are different browser cookie origins; consistently use one URL.

| Environment variable | Default | Behavior |
| --- | --- | --- |
| `PORT` | `4173` | HTTP port, also used in printed URLs |
| `DATABASE_PATH` | project-relative `data/household.sqlite` resolved from server location | Alternate SQLite path; seed script uses the same variable |
| `OPENAI_API_KEY` | unset / blank | Optional server-only secret for a future chatbot; never serialized to the frontend |
| `PLAYWRIGHT_MODULE` | `playwright` | Optional import target for browser QA only |

The server imports `server/env.mjs` before database/port initialization. It uses Node's built-in `process.loadEnvFile` to load the `.env` beside `package.json`, independent of the launching directory. Existing shell variables take precedence, and a missing file is permitted. Optional `OPENAI_API_KEY` is reserved for future backend chatbot code; no OpenAI calls, SDK, chatbot route or frontend key access has been added. The application still runs without a key. `.env*` files are ignored by Git with an exception for the blank `.env.example` template. Packaging does not copy `.env` files; a packaged runtime needs its own private environment configuration. Environment contents must never be included in API responses, frontend code, logs, audit manifests or shared archives. This local plaintext file is not an encrypted secret vault.

Packaging copies `public/`, `server/`, `migrations/`, `package.json` and `README.md` into `build/`. It does not compile, run tests, clean stale build files, copy the database, copy demo credentials/data, or publish anything. It also does not copy `scripts/`, `tests/`, `start.bat`, `DEMO.md` or this specification: consequently the copied package's `test`, `build` and `seed:demo` commands reference files absent from that package. The supported packaged startup is `node server/index.mjs` from `build/`; it creates its own default database under `build/data/`.

## 6. SQL persistence model

### 6.1 Physical tables

| Table | Columns | Constraints and purpose |
| --- | --- | --- |
| `accounts` | `id TEXT`, `email TEXT NOT NULL`, `password TEXT NOT NULL`, `created_at TEXT NOT NULL` | ID primary key; unique email; password field contains salt/hash, not plaintext |
| `sessions` | `token TEXT`, `account_id TEXT NOT NULL`, `expires INTEGER NOT NULL` | Token digest primary key; account FK with cascade deletion; expiry is Unix milliseconds |
| `recovery` | `token TEXT`, `account_id TEXT NOT NULL`, `expires INTEGER NOT NULL` | Reset-token digest primary key; account FK with cascade deletion |
| `mail` | `id TEXT`, `recipient TEXT NOT NULL`, `link TEXT NOT NULL`, `created_at TEXT NOT NULL` | Local email sink; no account FK; link contains the usable plaintext reset token |
| `households` | `owner TEXT`, `data TEXT NOT NULL`, `revision INTEGER NOT NULL DEFAULT 0` | Owner primary key and account FK with cascade deletion; full household JSON |

The schema is **not normalized into expense/staff/payment tables**. Nested records have no SQL foreign keys, SQL uniqueness rules, amount checks or JSON schema constraints. Validation exists in application code. SQLite's declared type affinities are used; tables are not `STRICT`.

The schema file executes on every startup using `CREATE TABLE IF NOT EXISTS`. There is no migration version table, rollback tooling, forward migration runner or automatic data conversion. Changes to existing table definitions require an explicit migration process beyond this initial setup.

### 6.2 Household JSON contract

All dates below are strings unless noted. IDs generated by the UI use `crypto.randomUUID()`; demo IDs are deterministic `demo-N` strings.

| Property | Record fields used by the application |
| --- | --- |
| `expenses[]` | `id`, `category`, `subcategory`, `amount` number, `period` (`YYYY-MM`), `date` (`YYYY-MM-DD`) |
| `staff[]` | `id` monthly-record ID, `identity` lasting person ID, `name`, `role`, `salary` number, `period`, `active` boolean, `created` date, optional `endDate` date |
| `absences[]` | `id`, `identity`, `date`, `deduct` boolean |
| `advances[]` | `id`, `identity`, `amount` number, `note` string, `date` |
| `obligations[]` | `id`, `label`, `period`, `amount`, `paid` boolean; optional `paidAt` ISO timestamp; staff obligations carry `staffId`; utility obligations retain copied expense fields including `category` and `subcategory` |
| `alerts[]` | `id`, `text`, `dismissed` boolean; optional `staffName` for absence alerts |
| `avatar` | `null` or an image data URL |
| `sample` | Optional boolean used for the sample-workspace banner and clear action |

Ownership is supplied by the containing `households.owner` row, not a trusted owner field in each nested object. Lasting identity is scoped to that household JSON. The same identity string in a different account does not link those accounts.

### 6.3 Write and concurrency contract

- Reads for a new account return an empty household and revision `0` without creating a household row.
- A revision-0 write inserts revision `1`, or updates a preexisting revision-0 row.
- Other writes update only `WHERE owner = authenticated_id AND revision = supplied_revision`.
- A successful write increments the stored revision by one. No affected row produces HTTP `409`.
- A household mutation is one SQLite write, so the complete JSON replacement is atomic. There is no per-record versioning, merge or mutation log.
- Password reset and demo account creation use explicit transactions. Signup/session creation and recovery-message creation are not each wrapped in a shared multi-statement transaction.

## 7. HTTP API contract

Request/response bodies are JSON unless otherwise noted. Cookie authentication is automatic for same-origin browser requests. There is no bearer-token or public integration API.

| Intended method and route | Input | Success | Important failures |
| --- | --- | --- | --- |
| `POST /api/signup` | `{email,password}` | `200 {user:{id,email}}`, session cookie | `400` invalid email/password; `409` existing account; `429` throttle |
| `POST /api/login` | `{email,password}` | `200 {user:{id,email}}`, session cookie | `400` invalid fields; `401` wrong credentials; `429` |
| `POST /api/logout` | No body required | `200 {ok:true}`, cleared cookie; deletes matching session | Foreign Origin: `403`; no session is still success |
| `GET /api/session` | Session cookie | `200 {user:{id,email}}` | `401` missing/expired session |
| `POST /api/forgot-password` | `{email}` | `200 {ok:true,message}` whether account exists or not | `400` invalid email; `429` |
| `GET /api/recovery-access?token=...` | Raw token in query | `200 {valid:boolean}` | Expired/unknown token returns `valid:false` |
| `POST /api/reset-password` | `{token,password}` | `200 {ok:true}`, cleared cookie | `400` invalid/expired/consumed token or invalid password; `429` |
| `GET /api/household` | Session cookie | `200 {data,revision,user}` | `401`; internal failures `500` |
| `PUT /api/household` | `{data:<entire household>,revision:<integer>}` | `200 {revision:<next>}` | `400` validation/JSON/revision; `401`; `403` Origin; `409` conflict; `413` size; `500` storage |
| `GET /api/local-mail` | No login required | `200 {messages:[{id,recipient,link,created_at}]}`; newest 30 | No account filtering or access challenge |

The “intended method” column documents UI usage. `/api/session`, `/api/recovery-access` and `/api/local-mail` dispatch by pathname without a method restriction. Household supports only GET/PUT. Auth mutations require POST. Unsupported non-GET/HEAD requests otherwise return `405`; unknown GET/HEAD paths return `404`.

Global request collection rejects bodies exceeding **5,000,000 bytes** with `413` and a text response. Household validation also checks declared content length and raw string length against 5,000,000. Authentication JSON parse failures reach the outer server catch and currently return a generic **500**, rather than a structured 400. There is no uniform error envelope across text/static/JSON errors.

Static files are served from a fixed allowlist (`app.js`, `auth.js`, `domain.js`, `demo-data.js`, `style.css`) and the HTML shell. The database, source server modules and arbitrary file paths are not exposed by that allowlist.

## 8. Accounts, sessions and recovery

### 8.1 Signup/login

- Email is trimmed, lowercased, checked with a basic regex and limited to 254 characters. There is no email verification or deliverability check.
- Password must contain a non-whitespace character and be at most 1,024 JavaScript string characters. No minimum strength, confirmation field, complexity rule or breached-password check exists. The submitted password itself is not trimmed before hashing.
- Password storage is `saltHex:derivedKeyHex`: 16 random salt bytes, scrypt-derived 64-byte key using Node's default scrypt parameters. Comparisons use `timingSafeEqual` after derivation.
- Session tokens contain 32 random bytes encoded as 64 hexadecimal characters. SQLite stores the SHA-256 digest; only the raw cookie is sent to the browser.
- Session lifetime is 30 days, absolute rather than sliding. Multiple sessions are allowed. Login does not revoke other sessions.
- Cookie: `household_session`, `HttpOnly`, `SameSite=Strict`, `Path=/`, `Max-Age=2592000`. It intentionally has no `Secure` attribute for localhost HTTP.
- Logout revokes the matching session and expires its cookie. Password reset revokes all sessions for that account.
- Native form submission supports Enter. Buttons show in-progress labels and feedback. Successful account creation immediately signs the account in.

Auth rate limiting is an in-memory map keyed **only by endpoint pathname**: first 40 requests per endpoint per 15-minute window are allowed, later requests get `429`. It is shared by all users of this server process, resets on restart, and is neither per-IP nor per-account.

### 8.2 Recovery

For a recognized email, forgot-password deletes that account's previous recovery records, creates a new random token, stores its digest with a one-hour expiry, and inserts a message containing a raw-token link into `mail`. Unknown but syntactically valid emails receive the same response text.

The reset screen validates the link even when a session exists. Reset rechecks the token and expiry, derives the new password hash, begins an immediate transaction, consumes the token, changes the password, deletes the account's sessions and remaining recovery records, commits and clears the browser cookie. It returns the user to login.

**Local delivery is not real email.** No SMTP/HTTP email provider is configured. `/local-mail` and `/api/local-mail` intentionally expose all local recovery messages without authentication. Anyone able to access this local server can use a live recovery link for any local account. Although the `recovery` table stores token digests, the `mail.link` field stores the complete usable token in plaintext. This is a development facility and a significant exception to the original requirement that every account-specific item be private.

## 9. Screens, navigation and presentation

| URL | As-built screen |
| --- | --- |
| `/` | Login, or redirect-in-browser to dashboard when authenticated |
| `/signup` | Email/password signup, or dashboard when authenticated |
| `/forgot-password` | Recovery request and link to local mail inbox, or dashboard when authenticated |
| `/reset-password?token=...` | Token-aware new-password screen; accessible regardless of existing session |
| `/local-mail` | Development recovery-email inbox |
| `/dashboard` | Totals, alerts, spending charts, category detail and staff summary |
| `/dashboard/overview` | Staff overview or selected person's details in the same URL |
| `/dashboard/expenses` | Current-month form and expandable breakdown |
| `/dashboard/reports` | Unpaid groups, aging summaries, annual/month/category reports |

Selecting staff, year, month, category or role is in-memory UI state and is not encoded in the URL. Reload returns to that route's default view. Wide screens have a fixed sidebar and active navigation. Mobile has a toggleable sidebar; navigation rerenders it closed and Escape closes it. The menu does not implement a full modal focus trap or overlay.

The style is a light background with green accents, rounded cards, labelled controls, custom inline SVG icons and responsive grids. Breakpoints include 1500, 1150 and 700 CSS pixels. Wide tables scroll horizontally inside their cards. Native dialogs confirm destructive actions. Toasts use a live status region, and staff rows support Enter/Space.

These are implemented accessibility affordances, not WCAG certification. Contrast, screen-reader experience, mobile focus management, reduced-motion behavior and full keyboard chart navigation have not received a formal audit.

## 10. Feature behavior and business rules

### 10.1 Catalog

The original category data was unavailable. This explicit starting catalog is hardcoded in `domain.js`:

| Category | Subcategories/roles |
| --- | --- |
| Food & Groceries | Groceries; Dining Out |
| Home & Living | Rent; Maintenance; Shopping |
| Household Help | Cook; Driver; Gardener; Housekeeper |
| Transport | Fuel; Public Transport |
| Utilities | Electricity; Gas; Internet; Water |

Forms sort categories and the selected category's items alphabetically. Changing category/subcategory clears dependent selections. No catalog editor or database catalog exists.

### 10.2 Ordinary expenses

- UI entries always use the browser's current month and date. No historical-month expense editor exists.
- Select category/subcategory; an existing current-period record prefills its amount and switches the submit button to update mode.
- New saves add one record; updates replace the amount and retain the original record date/ID.
- The uniqueness key is category + subcategory + period within the household.
- Zero is permitted; negative values are rejected. Inputs use `step=0.01` and `max=1000000000`. Server enforcement differs: see section 12.
- Creating a Utilities record also creates a separate unpaid obligation with the original amount and accounting period. Updating the expense leaves that obligation unchanged, even when paid.
- Positive breakdowns omit zero ordinary records. A zero record still qualifies a month for the average denominator. It can be updated through the form but has no breakdown delete control while zero.
- Deleting an expense removes that selected ID. For a utility it also removes **all unpaid** obligations for that utility subcategory across periods. Paid obligations remain. The UI confirms that broader scope first.

### 10.3 Staff creation, updates and removal

- Household Help changes the expense form into a staff form. A subcategory is a role. Select a current active person or enter a new name; populated choices disable one another.
- Existing selection updates base salary only. New selection creates a monthly staff record and unpaid salary obligation, not an ordinary expense.
- Duplicate active names for the same role/period are rejected after trimming and case normalization, in both client and server validation. Different roles can share names.
- New records reuse an existing identity for the exact same name and role; otherwise they receive a new identity. `created` is the date this monthly record is added, even when identity is reused.
- Staff removal marks the selected monthly record inactive and assigns today's end date. All obligations linked by that record's `staffId`, including paid ones, are deleted. Other monthly records, absences and advances remain.
- Overview lists current-period active staff, base salary, total/deductible absences, all-time advances and calculated remaining salary. Dashboard uses a compact version.
- Details include attendance, advances and a 12-month base-salary history with year selection. History sums all monthly records for the identity, including inactive ones. Available years come from those records' `period` fields and default to the latest.
- An entirely departed person's history remains in data but is not independently reachable through the active-only overview. No former-staff browser is implemented.

### 10.4 Salary calculation

```text
days = actual days in staff record's accounting month
absence_count = all identity-linked absences in that period
deductible_count = those absences with deduct = true
absence_deduction = deductible_count × salary / days
advances = sum of all advances for identity, across all dates
remaining = max(0, round(salary - absence_deduction - advances))
```

Daily rate is not rounded before deduction. Only the final result is rounded to whole rupees and clamped at zero. No free-absence allowance, salary proration for employment dates or automatic advance settlement exists. Base expenses and original obligations do not change when attendance/advances change.

### 10.5 Attendance

- Opening a staff detail loads saved absences for the current month into a pending set. Navigation can visit arbitrary months, including future months.
- First visiting another month loads that identity's saved dates for that month and records it as visited. Returning to an already-visited month preserves pending edits.
- A click toggles the pending date. New-absence deduction checkbox defaults to false. Selected dates and already deductible days have distinct styling.
- Confirm removes saved dates that are in visited periods but absent from the pending set, and adds newly pending dates using the current deduction checkbox. Unchanged dates retain their flags. Other identities and unvisited periods remain untouched.
- Cancel returns to the saved current-month selection, current calendar month, cleared deduction checkbox and a reset visited-period set.
- Confirm rerenders with the deduction checkbox cleared. There is no separate reclassification control for an unchanged saved day.
- Current salary counts remain current-month based; editing another month changes saved history without making it the current salary period.

### 10.6 Advances

Advances are identity-linked. Add records a positive amount, optional note and today's date. Edit changes amount/note but preserves the date. Delete removes the record after confirmation. Add is disabled while an inline add/edit form is open. Save/Cancel close the form. Empty lists show a finished state.

There is no date picker, advance repayment, monthly reset, settlement, salary cap or automatic conversion into an expense. All advances persist until explicitly edited/deleted.

### 10.7 Payments

Unpaid obligations are grouped by their stored `label`: utility subcategory or `Role - Name`. One group can be expanded at a time. Each item displays its accounting month and amount. Mark as paid sets `paid=true` and `paidAt` to the browser-generated ISO timestamp, then saves the household. It disappears from unpaid lists.

No due-date input exists. Current-month obligations are also labelled overdue. There is no payment undo, partial amount, bulk payment, receipt or paid-obligation UI. Stored labels are snapshots; the server does not rebuild them from staff records.

### 10.8 Profile images

The sidebar avatar opens an image dialog. Browser selection accepts JPEG, PNG and WebP up to `2 × 1024 × 1024` bytes. `FileReader` produces a data URL, saved as `avatar`. Remove restores `null` and the placeholder. Server validation checks the data-URL syntax/type prefix and a 2,800,000-character limit, not decoded magic bytes or an exact binary-size limit. There is no cropping, resizing, image re-encoding or separate file/object store.

## 11. Totals, reports, charts and alerts

### 11.1 Financial calculations

```text
period_total(p) = sum(ordinary expense amounts in p)
                + sum(base salary of active staff records in p)

current expense display = whole-rupee formatted period_total(current)
total overdue = sum(amount for every unpaid obligation)

average window = current month + preceding two months
qualifying month = has an ordinary record OR an active staff record
average = floor(sum(window period totals) / count(qualifying months))
          or 0 when none qualify
```

Spending ignores paid state, absences and advances. The six-month chart includes current month, oldest first, with zero for missing periods. Category breakdowns use positive ordinary amounts and active salaries; Household Help subcategories aggregate by role. Shares use the displayed subtotal. Legend tooltips carry rupees and one-decimal percentages.

Doughnut legends and ring clicks select/toggle categories. The ring uses pointer coordinates and angular cumulative shares. Ordinary subcategory slices have no deeper destination. Household Help role selection can show a six-month absence line per currently active person in that role, using lasting identity and all absence flags. Missing counts are zero. Close actions reset dependent selections.

Historical reports choose a year, then a month, then category detail. Available years are collected from **accounting periods**, rather than the original specification's expense/creation-date fields. Default is latest year. Selecting a month clears category/role detail; closing the month closes dependents. Staff role detail excludes records with an end date before the selected month's end. Individual history retains inactive records; general costs exclude them.

Charts are generated from memory with no per-selection server fetch. Initial loading is visible; changing year/category has immediate rendering rather than a fetch/loading cycle. Bars show title/label amounts; doughnut native tooltips are on legends, not dedicated slice-hover elements. The SVG absence graph uses integer-formatted labels but may repeat tick values when the maximum count is small.

### 11.2 Aging

```text
due = local midnight on the first day of obligation.period
days = floor((browser_now - due) / 86,400,000)
0–30 bucket: 0 <= days < 30
30–60 bucket: 30 <= days < 60
total: all unpaid, including age >=60 and future obligations
```

Exactly 30 days goes only in the second bucket; exactly 60 is in neither displayed bucket but stays in the total. Fixed elapsed milliseconds across daylight-saving transitions may differ from counting local calendar dates.

### 11.3 Alerts

Alerts evaluate on authenticated initialization and each normal save. The spending condition is strict: previous eligible total must be positive and current eligible total must exceed 115% of it. Integer multiplication by 100/115 avoids an exact-threshold floating-point comparison issue for integer amounts.

The **as-built employment eligibility algorithm** is: sort all staff records by descending accounting period; for each lasting identity select the first record whose creation date is on/before the evaluated month-end and whose end date is absent or on/after that end. Add those selected salaries to that period's ordinary expenses. It does not require a matching accounting period or `active=true`. Thus later salary values can influence earlier eligible totals, and another eligible monthly record can survive deactivation of one record. Review this separately from period-based chart totals; exact equivalence to the earlier application's alert algorithm has not been established.

Absence alert condition is >2 absences for active current-month staff. Both deductible and non-deductible days count. Texts are the original spending-increase message and `[Name] has been absent more than 2 days this month.` Identical text is never duplicated, including dismissed messages. Dismissal persists indefinitely without month-specific identity. Absence alerts are removed only when no active staff record with that name exists anywhere in the household, which may include historical monthly records. Other alerts are not removed just because conditions cease.

## 12. Server validation and enforcement boundary

Server validation requires six arrays, each at most 30,000 records, and a syntactically valid avatar/null. Each record must have a nonempty ID up to 100 characters, unique **within its array**.

| Record | Checks enforced |
| --- | --- |
| Expense | Finite numeric amount 0–1,000,000,000; valid period/date; category/subcategory in catalog; category is not Household Help |
| Staff | Finite salary in same range; valid period/creation date; nonempty name up to 100; nonempty identity up to 100; known role; boolean active |
| Absence | Known staff identity; valid date; boolean deduct; no duplicate identity/date |
| Advance | Known staff identity; finite positive amount up to 1 billion; valid date; string note up to 300 |
| Obligation | Finite nonnegative amount up to 1 billion; valid period; nonempty label up to 300; boolean paid |
| Alert | Nonempty text up to 1,000; boolean dismissed |
| Household | Expense uniqueness by category/subcategory/period; active staff uniqueness by period/role/normalized name; revision is nonnegative safe integer |

`period` matches `YYYY-(01..12)`. Date validation regex plus ISO round-trip rejects impossible calendar dates. Monetary values are JavaScript floating-point numbers; the server does not enforce two-decimal precision or integer paise. Browser HTML `step` is not a server-side invariant.

Unknown object fields are retained. Optional `endDate`, `paidAt`, `staffId`, alert `staffName`, and sample metadata are not fully schema-validated. Payment-to-staff/expense referential consistency and automatic obligation creation are **not** enforced server-side. The API accepts an account owner's complete replacement document rather than separate domain commands. A direct authenticated client can bypass UI restrictions, edit historical months, change paid state/amounts, invent valid alerts, or omit obligations. Ownership isolation is enforced; authoritative financial workflow enforcement is incomplete.

## 13. Security and privacy posture

Implemented controls:

- Server-derived ownership for every household read/write, prepared SQL bindings, unique account emails and FK cascade behavior.
- Salted password derivation; random bearer secrets; session/recovery digest lookup; HttpOnly/SameSite cookies; expiry checks; session revocation on reset.
- Foreign nonempty `Origin` rejection for non-GET/HEAD requests. No permissive CORS headers.
- Allowlisted static routes, escaped user text in templates, upload type-prefix/size restrictions and request-size limits.
- Static responses set `Cache-Control:no-store`, `X-Content-Type-Options:nosniff`, `Referrer-Policy:no-referrer`, and CSP restricting scripts/connect to self, images to self/data, fonts/styles to allowed Google hosts, framing/base URLs and forms.
- Household JSON responses set no-store and nosniff; other auth JSON responses set no-store. The full static security-header set is not applied uniformly to every API response.

Limits requiring review:

- Local recovery inbox bypasses account privacy and stores raw-token URLs (section 8.2).
- No HTTPS, Secure cookie, disk encryption, database password, OS-user isolation, MFA or device management. Someone who can read the database can read financial records and local reset links.
- Origin checking accepts requests with no Origin and compares against an origin constructed from the request Host header. There is no trusted-host allowlist, CSRF token or DNS-rebinding-specific defense. Loopback binding alone should not be treated as a comprehensive browser-origin security boundary.
- Endpoint-wide throttle is volatile and can block unrelated users; no distributed rate limit or session-expiry cleanup job exists.
- Unknown-account login avoids scrypt while known-account login derives a hash; response text is uniform but timing is not deliberately equalized. Signup explicitly reveals email existence.
- Password reset uses the request origin for its link. No configured canonical origin or SMTP integration exists.
- No immutable audit trail, tamper-evident accounting log, access log, structured security event log, data retention policy or account-deletion workflow exists.
- No penetration test, dependency supply-chain attestation, static-analysis report or formal authorization review has been performed. Findings here are code-review observations, not validated exploit reports.

## 14. Demo data and review account

Demo seeding is explicit, never automatic at server startup:

```powershell
npm.cmd run seed:demo
```

Account: `demo@home-expense.local`; password: `HomeDemo!2026`. These are public local test credentials, not production secrets. The script derives a normal password hash, validates the generated data and transactionally inserts the account and household at revision 1. If that email already exists, it does not replace the password or records. Other accounts are unchanged.

The dataset is relative to the seed date and includes 18 consecutive months, 198 ordinary records, 64 monthly staff records, 94 absences and four advances. Four current active people cover three roles: Sunita Sharma and Kavita Patel (Housekeeper), Meera Singh (Cook), and Rahul Verma (Driver). An inactive former Gardener, Ramesh Kumar, is retained. Salary history includes older salary amounts and a later join date for Kavita.

Current spending is deliberately high enough to demonstrate alerts. Historical bills include paid timestamps and selected unpaid balances in older months. Sunita has three current absences, two deductible, and ₹1,500 across current/prior-month advances: in a 30-day month her ₹9,000 base yields ₹6,900 remaining. Rahul has ₹13,000 in advances against ₹12,000 salary, demonstrating clamping to zero. There is a current zero-valued Public Transport record.

Historical staff rows remain individually active to support original period-based report rules; they are not a daily employment-event ledger. Current sample dates may lie in the future if seeded very early in a month. Aging-band occupancy depends on the date/time/timezone: the generator does not guarantee both displayed buckets are populated on every possible seed date.

The empty-workspace “Explore sample data” action uses this same generator. The household is marked `sample=true`. Its dashboard clear action replaces the entire household with empty state, including any edits made during demo exploration. It does not delete the account. Existing seeded data does not roll forward automatically in future months.

## 15. Verification and evidence

### 15.1 Automated suite

`npm.cmd test` now runs 16 Node test cases across five files (including the environment-configuration follow-up):

| File | Coverage |
| --- | --- |
| `tests/calculations.test.mjs` — 8 tests | Expense replacement/original obligation amount; paid versus spending; absence/advance salary; leap February; cross-year average and zero records; aging boundaries; utility removal scope; sample validation; household authentication/isolation/Origin/revision behavior (some assertions share a test) |
| `tests/attendance-alerts.test.mjs` — 3 tests | Visited-period attendance diff and flag preservation; strict 15% threshold/dismissal deduplication; third absence and inactive-name removal |
| `tests/auth.test.mjs` — 1 integration test | Temporary real SQLite server; signup/login/logout, malformed email/wrong password, cookie flags, two-account isolation, conflict, restart persistence, recovery token validity/consumption, password change and session revocation |
| `tests/demo.test.mjs` — 2 tests | Multi-year connected sample, counts/current staff, salary scenarios, aging/alerts/inactive staff; generation at year boundaries and leap February |
| `tests/environment.test.mjs` — 2 tests | Server-only environment loading from another working directory, shell-variable precedence, missing-file behavior and Git ignore rules; the auth integration test additionally checks blocked secret-file paths and absence of a synthetic secret in public responses |

The original 14-test audit snapshot is in `qa/audit-test-results.tap`; it predates the environment-configuration follow-up. The subsequent 16-test suite passed during that change. The original source manifest is retained as a baseline and will show the later source/documentation changes. Test files use fixed local ports 43871/43872 and temporary database directories; port conflicts can prevent verification. Integration cleanup deletes only the generated temporary databases. The data fixtures are synthetic.

### 15.2 Browser workflow

`scripts/browser-check.mjs` requires an externally available Playwright package and installed matching Chromium. It is not part of `npm test`. During implementation the available local Playwright installation was used; that machine-specific installation is not bundled or a runtime requirement.

Example for a reviewer with Playwright already installed:

```powershell
$env:PLAYWRIGHT_MODULE = 'file:///absolute/path/to/playwright/index.mjs'
node scripts/browser-check.mjs
```

The script starts a disposable server/database, signs up a test account, adds/updates a utility, adds staff, records a deductible absence and advance, pays a bill, drills into reports, reloads, checks 390px mobile navigation/overflow, logs out and checks page errors. It writes desktop/mobile screenshots. A separate implementation-time browser check verified the actual seeded demo login, a previous-year category drilldown and four active staff rows. That separate ad hoc check is not a committed standalone script.

Available screenshots include `qa/dashboard-desktop.png`, `qa/staff-mobile.png` and `qa/demo-dashboard.png`. They are snapshots of synthetic data at capture time, not live assertions or evidence of complete feature coverage.

### 15.3 Coverage boundaries

No claim is made that all paths are automated. Formal coverage percentages are not measured. Not exhaustively tested: image upload/removal and malformed image payloads, all validation branches, auth throttle exhaustion, expired session/recovery clocks, all destructive UI paths, all duplicate-name variants, keyboard/screen-reader interaction, every browser/device, DST transitions, large datasets, concurrent recovery requests, database corruption/disk-full handling, and public-network security.

### 15.4 Source identity

`qa/audit-source-manifest.json` records SHA-256 hashes of the reviewed source, tests, schema and operational files, plus runtime information. It excludes live databases, personal records, generated `build/`, screenshots and this specification. It is a snapshot aid, not a signed release or proof against subsequent modification. Compare each listed file's hash before relying on evidence.

## 16. Differences from the original business specification

| Area | Current implementation / difference |
| --- | --- |
| Email recovery | Working local token/reset flow, but delivery is an unauthenticated development inbox rather than real account email |
| Account-specific privacy | Household data is scoped; local recovery-message visibility is an explicit exception |
| Original catalog | Replaced with the declared starting catalog; original external catalog not recovered |
| Monetary/advance validation | New positive-advance rule, UI two-decimal steps and upper limit; server floating-point precision not constrained to two decimals |
| Avatar rules | New file-type/size limits; base64 inside SQLite rather than a separate image service |
| Date/year sources | Expense/report years come from accounting periods; user-entered historical data currently aligns, but arbitrary documents need not |
| Employment alerts | A specified date-based approximation exists; algorithm and its selection effects are documented in section 11.3, not proven identical to v1 |
| Calendar scope | Visiting non-current months loads and allows editing their saved dates; this is an explicit implementation choice beyond current-month initial selection |
| Breakdown placement | On larger screens the current-month list is beside the form; it stacks on narrow screens |
| Loading states | Initial load and saves/auth show progress; local in-memory year/category changes are immediate rather than separate fetch/loading phases |
| Chart tooltips | Native titles/legend tooltips and SVG titles, rather than a dedicated interactive tooltip system on every slice |
| Inactive history | Preserved, but no separate route to inspect an entirely former staff member |
| Business enforcement | UI transformations implement workflows; server accepts validated whole-account replacement data rather than authoritative per-operation commands |

The earlier original project/database was not imported. No Supabase restoration, real-data migration, category reconciliation or historical reconciliation has been performed.

## 17. Prioritized audit findings and follow-up work

These items describe the current code; documentation work does not remediate them.

| ID | Priority/context | Finding | Suggested follow-up before wider use |
| --- | --- | --- | --- |
| A01 | Blocking for public/shared hosting | Unauthenticated recovery inbox exposes live reset links for every account | Remove/disable development inbox; configure authenticated external delivery and token-retention policy |
| A02 | High for untrusted clients | Whole-document API accepts owner-supplied financial workflows and timestamps | Server-side domain commands, recalculation and referential checks; restrict immutable/history transitions as needed |
| A03 | High for network exposure | HTTP/no Secure cookie; Host/Origin trust assumptions; no independent CSRF token | Trusted hosts/origin, HTTPS and hardened cookies, intentional CSRF policy; reassess deployment architecture |
| A04 | Financial correctness review | Employment eligibility can select later salary values for earlier alert periods; active historical rows can retain name alerts | Agree exact employment-history semantics and add representative multi-record tests |
| A05 | Operational | One JSON blob, full payload per edit, synchronous database calls, no paging | Measure realistic sizes; normalize records and implement scoped endpoints when needed |
| A06 | Operational | No migration ledger, restore verification, scheduled backup, encrypted backup or corruption recovery | Add versioned migrations, backup/restore procedure/tests and chosen retention/storage policy |
| A07 | Correctness/UX | Fixed browser startup date; elapsed-ms aging over DST; floating-point money | Recompute current date on appropriate events; choose calendar/timezone policy and integer minor units |
| A08 | Security/availability | Volatile endpoint-wide throttling; old sessions/reset/mail rows never automatically pruned | Per-principal/IP controls, expiry cleanup and data retention |
| A09 | Error handling | Some malformed auth bodies become 500; save rollback restores data but not all form/UI state; conflict reload errors are not separately handled | Normalize error responses and preserve pending inputs where appropriate |
| A10 | Packaging | Copied package commands reference scripts/tests absent from build; stale files aren't cleaned | Define a distribution manifest or separate runtime package and reproducible clean packaging |
| A11 | Verification | No accessibility certification, load test, pen test or full branch coverage | Plan independent reviews and acceptance tests before declaring production readiness |
| A12 | Privacy | Google Fonts creates external requests; database/mail are not encrypted | Bundle fonts for offline/private presentation; choose OS/disk controls and remove real data from review artifacts |

Do not interpret all priorities as relevant blockers to a single-user loopback demo. They identify what changes when the trust/deployment context expands.

## 18. Local operations, backups and audit checklist

### Backup/restore

1. Stop the server cleanly with Ctrl+C and wait for exit. Do not copy only the main SQLite file while writes may still be active in WAL.
2. Copy the complete `data/` folder to your selected backup location. The copy contains sensitive financial data, password hashes and possible recovery links.
3. Restore with the server stopped, replacing the intended database directory with a compatible backup.
4. Start using the same `DATABASE_PATH` and verify login and expected records. This application does not automate or attest this restore procedure.

Running a packaged copy uses its own default data path. To use the original database intentionally, set an absolute `DATABASE_PATH`; do not run multiple different code versions against the same live database without reviewing compatibility.

### Suggested independent review sequence

1. Compare source hashes with `qa/audit-source-manifest.json`; identify any changes since capture.
2. Confirm Node/SQLite versions and inspect the declared dependency-free runtime and optional font/browser-QA dependencies.
3. Run the Node suite with isolated temp databases; examine assertions rather than only the pass count.
4. Run browser QA using a separate disposable database; inspect console/network errors and screenshots.
5. Use the demo account for the walkthrough in `DEMO.md`; test a separate empty account for ownership isolation.
6. Inspect API payloads, revision conflict handling, reset behavior and the local-inbox privacy exception.
7. Evaluate original acceptance examples against sections 10–12 and differences in section 16.
8. Assess unresolved findings in section 17 under the intended deployment and data-sensitivity context.
9. Review backup restoration, deletion scopes and raw JSON tampering explicitly before trusting valuable historical data.

No deployment, independent certification, production approval, complete v1 parity claim or historical-data recovery is implied by this document.
