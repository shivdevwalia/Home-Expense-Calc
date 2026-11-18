# Local delivery and review status

This repository contains an implemented Next.js/TypeScript frontend, FastAPI backend, normalized PostgreSQL financial records, Python authentication, and a persistent LangGraph assistant with explicit approval gates. It is independent of Supabase. V2 is preserved in its sibling folder; no deployment or real-data import has occurred.

## Evidence

- 48 backend tests passed against real PostgreSQL, including finance boundaries, tenancy, sessions/recovery, profile validation, migration reconciliation, demo generation, atomic approvals, stale/cancelled/replayed proposals, concurrent execution, graph persistence/resume, provider-failure recovery, tool restrictions and execution/context budgets. The opt-in paid live test is skipped by default.
- Eight frontend tests passed; strict TypeScript and optimized Next build passed.
- Playwright core flow passed: signup, utility create/replace, staff attendance/advance, payment and mobile navigation. Separate demo flow passed: historical data, report year selection, avatar dialog and missing-provider feedback.
- Ruff passed and Alembic reported no model/schema drift. Real local Mailpit recovery delivery succeeded for the synthetic demo, without sending external email.
- Actual V2 import dry run found one account and no validation errors; no destination mutation. Synthetic import tests verified source bytes unchanged and migrated password rehash on login.

Default tests use actual PostgreSQL services with deterministic model stand-ins. Separate opt-in real-provider tests now have sampled passing results documented below; they do not certify all natural-language requests. See PROGRESS.md for updates that supersede this snapshot.

## Remaining gates

1. Sampled live-model reads/comparisons, clarification, single/compound/conditional approvals, cancellation, persistence/resume and exactly-once replay have passed across initial and targeted reruns. See [LIVE-AI-VERIFICATION.md](LIVE-AI-VERIFICATION.md) for fixes, exact evidence and costs. Broader adversarial/model-quality checks and ongoing budget monitoring remain necessary before wider use; these examples do not certify future responses.
2. Choose production hostnames/TLS, standard PostgreSQL credentials/roles/backup retention, SMTP delivery and secret management. Development Compose passwords and Mailpit are local fixtures, not public-hosting configuration.
3. Perform independent security and accessibility reviews, realistic load testing and backup restoration rehearsal. There is no formal certification or measured full branch coverage.
4. Review the documented financial compatibility decisions and the private migration dry-run report before authorizing a real import. Never import over occupied destination accounts.
5. Run CI in the chosen Git provider. Workflow source exists; it has not been pushed or executed remotely.

## Operational limits

The app has no automatic salary rollover, advance settlement, recurring bills, shared-household roles, partial payments or payment undo. All-time advances and original obligation amounts are deliberate compatibility rules. Historical active-only general reports can change when salary records are deactivated; individual history remains retained.

The current implementation uses synchronous database/model/SMTP calls with bounded provider requests. It has no distributed job queue, streaming tokens, automated retention scheduler, backup scheduler or external monitoring service. Transactional approval receipts protect against replay even if graph completion fails. Checkpoints and conversation records contain sensitive household data and need the same protection as financial records.

Readiness for public use is a review decision after these gates, not an inference from the local test count.
