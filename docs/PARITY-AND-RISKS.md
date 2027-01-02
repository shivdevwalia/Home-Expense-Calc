# V2 to V3 parity and financial compatibility register

The workflows below are implemented. Verified evidence and remaining review limits are recorded in `../PROGRESS.md`; the last column identifies the checks to assess, not a claim of exhaustive coverage. V2 references resolve under `../../home-expense/`; original requirements are archived beside this file. Never treat a matching screen title as verified parity.

| ID | Workflow / required behavior | V2 source | V3 verification required |
|---|---|---|---|
| AUTH | Signup/login/logout; Enter submission; sessions; redirects | server/index.mjs; public/auth.js | Argon2/session/API and browser tests; CSRF; revocation; two-user isolation |
| RESET | Recovery, usable single-use reset while signed in | server/index.mjs; auth.js | Real SMTP sink delivery; expiry/replay/revocation; no public mail route |
| AVATAR | Upload/replace/remove and reload | app.js profileDialog | MIME decode/re-encode/size tests; scoped fetch/delete; browser flow |
| CATALOG | Sorted categories/dependent subcategories; special names | domain.js catalog | Seeded stable catalog, no unauthorized category change |
| EXPENSE | Monthly create/replace/prefill/zero/delete | domain.js upsertExpense/removeExpense; app.js | Decimal DB uniqueness, versions, API/UI cases |
| UTIL | New expense creates original unpaid obligation; update preserves original | same | Transactional expense+obligation; no accidental sync; paid spending unchanged |
| STAFF | Multiple staff/role; normalized duplicate name checks; lasting identity | app.js bindExpense | Scoped identities, salary history, identity reuse by name ignoring letter case |
| REMOVE | Monthly deactivation; preserve identity; broad obligation removal | app.js bind | Explicit scope previews, retained audit evidence, history unaffected elsewhere |
| ATTEND | Navigable multi-select; confirm diff/cancel; flag preservation | domain.js applyAttendance; app.js calendar | Identity/date unique; visited-month scope; current totals; no future block invented |
| SALARY | Actual month days, final half-up rounding/clamp; all-time advances | domain.js salary | Decimal 9000/30/2/1000 =>7400; leap-year, overflow, zero |
| ADVANCE | Add/edit/delete optional note; original edit date retained | app.js advanceForm/bind | Positive Decimal inputs; service reuse in AI; no chart double-count |
| HIST | 12-month identity salary chart including inactive | app.js personDetails | Multi-year records, missing-zero months, inactive retention |
| TOTAL | Ordinary+active base salaries; paid/net status irrelevant | domain.js total | Independent financial-report assertions |
| AVG | Last three months, exclude empty/include zero, floor | domain.js average | December/January; 10000/no-record/14000=>12000, zero=>8000 |
| TREND | Six-month bars, category/role rings, attendance lines | app.js dashboard/detailCharts | Real API/recharts drilldown; resets/close; mobile/empty states |
| ALERT | >15%, >2 absences, exact-text dedupe/dismissal | domain.js updateAlerts | Threshold tests; dates/historical defects documented below |
| PAY | All unpaid, first-of-month age, 0–30/30–60, grouped mark-paid | domain.js aging; app.js reports | Exact30/exact60, future, older60, idempotency/history |
| REPORT | Year/month/category/subcategory; active/inactive distinctions | app.js reports/subBreakdown | Period and end-date filters; original date-year availability distinction |
| UX | Responsive sidebar, errors/loading/empty, one expansion | app.js; style.css | Vitest and Playwright desktop/mobile, keyboard checks |
| DEMO | Opt-in connected history, isolated account | demo-data.js; seed-demo.mjs | New destination only; existing data unchanged |
| AI | Reads, increment vs replacement, complex/conditional operations, HITL | New V3 scope | Mocked model+real services; exact proposal binding, cancel/retry/resume/isolation |

## Decisions and ambiguities

1. **Advances:** compatibility default remains all-time, without settlement. A current-month-only policy needs explicit product authorization. Show scope in salary UI and AI previews.
2. **Obligations:** preserve original utility/salary obligation amounts after edits. Show mismatches; don't silently synchronize or substitute net salary.
3. **Removal:** original utility removal spans all unpaid periods; staff removal removes obligations including paid. Preserve visible outcome with soft deletion/audit retention instead of erasing evidence. A proposed change must enumerate affected records and costs. No destructive V2 migration/deletion.
4. **Inactive history:** preserve original general-report active-only rule and individual all-history rule, despite retroactive total changes. Add explanatory reporting metadata; do not claim ledger immutability without a separately approved policy.
5. **Alert employment basis:** V2 picks the latest eligible salary row even for older month ends; this can use a future salary amount. Original spec requires date-based eligibility but does not establish that selection bug. Design explicit period-effective selection, record the correction and regression tests before switching behavior; no silent unification with charts.
6. **Aging/timezone:** V2 subtracts local timestamps/86400000 and can drift across DST. Propose household-timezone calendar-day difference (documented defect correction). Retain exact bucket endpoints. Household default must be explicit and editable/configurable; INR does not imply a timezone.
7. **Money:** convert validated decimal strings to Decimal/NUMERIC; reject >2 decimal places for writes; half-up final salary rounding matches nonnegative JS Math.round. Import must report rather than silently truncate imprecise floats.
8. **Monthly recurrence:** none. Keep salary records per accounting period, linked to persistent identity. No unattended month copying.
9. **AI add vs set:** ordinary form sets/replaces. AI “add” is a deliberate increment action with original/new amounts and expected version, and requires approval. Ambiguous person/month/category requests ask clarifying questions rather than guessing.
10. **Authentication migration:** V2 scrypt hashes are not plaintext passwords. Preserve with explicit legacy verification/rehash or require recoverable reset; no conversion by hashing existing hashes.

## Audit observations

V2 schema and code confirm whole-JSON storage, browser-authoritative finance, no relational nested constraints, unsafe global recovery inbox, Host-derived Origin comparison, volatile endpoint-wide throttles, no migration ledger, optional field validation gaps, synchronous database access, no action audit ledger, raw reset links in the local mail table, and floating-point financial values. Existing security/financial documentation acknowledges these. The V3 design addresses them without assuming production data can be modified.

Dependency/runtime inventory: Node22/npm/git are present. System Store Python launcher fails. A workspace-local CPython3.12.14 was downloaded with uv; global link/registry creation failed but the direct runtime can be used. Docker engine is verified and the local PostgreSQL17 container is healthy; database and Docker tools need approved outside-sandbox execution in this environment. npm default cache is outside sandbox; use a workspace-local cache. No production connections have been attempted.


Implemented corrections: aging uses household-timezone calendar days; alerts use period-effective salary selection, name their month (so a dismissal covers that month only) and disappear once no longer true; returning staff are matched ignoring letter case, preferring an exact spelling; displayed money shows paise unless they are zero; same-month staff reactivation reuses the existing monthly row; obligation removal is soft/audited. These intentionally documented differences preserve the listed financial outcomes without claiming byte-for-byte V2 parity. Local-format legacy/demo accounts can log in and request recovery; new signup retains stricter email validation.
