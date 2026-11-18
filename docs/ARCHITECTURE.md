# V3 architecture and implementation decisions

Status: design accepted for implementation; consult workspace `../PROGRESS.md` for actual completion/verification.

## Boundaries

V3 lives in this sibling folder. V2, its private environment, SQLite data and hxcal.com remain untouched. No deployment. PostgreSQL is the only V3 application database. Tests of pure functions may run without PostgreSQL; database integration tests must use actual PostgreSQL and must not silently substitute SQLite.

Next.js App Router/strict TypeScript renders forms, Recharts charts and chat/approval cards. It proxies `/api/*` to FastAPI so browsers use same-origin cookies. No authoritative finance code or OpenAI key belongs in the frontend. Tailwind and shadcn-compatible primitives form a small reusable design system.

FastAPI uses Pydantic v2 request schemas, SQLAlchemy 2 repositories and Decimal services. Transactions and tenant-scoped lookups are mandatory for normal APIs and AI tools. SQLAlchemy mapped objects are not returned directly; response schemas expose only approved fields. Amounts serialize as decimal strings. UUIDs identify users/households/records; `NUMERIC(14,2)` stores money and check constraints enforce nonnegative expenses/salaries and positive advances.

## Normalized storage

Planned entities: users, households (single owner initially), sessions, password-reset tokens, rate-limit windows, categories/subcategories, monthly expenses, staff identities, employment/salary monthly records, absence days, advances, obligations, payments, alerts, avatar assets, conversations/messages, approvals, action receipts, audit events, import batches/source mappings. Financial child relationships carry household IDs and composite references where practical to prevent cross-tenant associations. Retain origin IDs and reconciliation evidence during import. Checkpointer tables use the official LangGraph PostgreSQL saver and a dedicated schema/role boundary where available.

Do not persist calculated remaining salary as a mutable source of truth. Report base spending, net salary and original obligations separately. Optimistic integer versions and row locks protect writes. Unique constraints prevent duplicate monthly expenses/absences and repeated payment execution. An audit event is written in the same transaction as financial mutation.

## Authentication

Argon2id through pwdlib; opaque random sessions stored by digest with expiry/revocation; HttpOnly cookies, Secure in production; explicit trusted origins and CSRF token tied to session for mutations. Public auth forms also enforce configured Origin. Fixed-window limits persisted in PostgreSQL allow multiple workers. Uniform recovery response; SMTP delivery to a configured provider or loopback Mailpit development service, with no public recovery inbox. Only hashed reset secrets in application tables. Password reset consumes one token and revokes all sessions transactionally. Imported V2 password hashes need a legacy verifier followed by Argon2 rehash at login, or an explicitly reported forced-reset policy; never rehash a hash as a password.

## AI graph and safety

Graph stages: model/tool selection -> bounded reads -> normalized proposal/preview -> interrupt for approval -> transactional execution -> verification -> final answer. Model responses do not choose a user/household scope. A backend-created context supplies both. Read tools use targeted service queries, never whole-household dumps or arbitrary SQL. Calendar references use the household timezone and server date.

Every financial write proposal uses strict discriminated Pydantic actions, before/after values, expected record versions, consequences and warning codes. Persist canonical JSON plus SHA-256 digest, authenticated user/household, conversation, expiry and status. Approval API receives only approval ID/digest and decision, not a replacement action set. Resume rechecks owner, expiry, digest and versions under locks. Execute atomically when possible, store a unique action receipt/idempotency key in the same transaction, and return that receipt on retries. Cancellation must never run writes. Checkpoint replay is not permission to execute another mutation. Persisting conversation/checkpoint/approval/audit metadata is operational state, not an unapproved household-finance change.

Use LangGraph `interrupt`/`Command(resume=...)` and PostgreSQL checkpoints. Bound model iterations, tool calls, action count, result rows, context messages, token output, total request time and concurrency. OpenAI key is a backend `SecretStr`, loaded from a chosen env file; never log key/environment/model request bodies containing private financial records. Existing V2 `.env` may be referenced by path without copying it. Model selection is configurable, not a guessed “latest” alias. Mocked model responses provide deterministic graph tests; real API checks are opt-in and capped.

## Migration/rollback

Importer must open V2 SQLite in read-only mode, perform dry-run validation first, report orphan references, decimal conversions, duplicate identities/names, unknown catalog entries, missing timestamps and obligation discrepancies. Never invent timestamps or settle advances. Import into an empty destination or explicit import batch using source-ID mapping and dedupe keys. Reconcile expense/salary/obligation totals per user/period before commit. Keep source unchanged and retain reports with restricted access. Rollback means returning to unchanged V2; reversing a V3 import requires an isolated batch-aware operation and explicit approval. hxcal.com migration is a separate unapproved task.

## Sources consulted

- https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/ (pwdlib/Argon2 guidance; V3 chooses opaque sessions rather than JWT)
- https://nextjs.org/docs/app/getting-started/installation
- https://docs.langchain.com/oss/python/langgraph/interrupts
- https://docs.langchain.com/oss/python/langgraph/persistence

These document technology contracts; they do not certify this application.
