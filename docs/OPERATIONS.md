# Local operations and deployment preparation

## Environment separation

The root `package.json`/`scripts/dev.mjs` workflow is development-only. It starts Compose dependencies and native reload servers; production hosts continue using the standalone frontend/backend commands below. Do not deploy the root supervisor or expose the Mailpit inbox. The development command does not apply migrations or download Python.

V2 remains separate. V3 Compose exposes PostgreSQL5433, Mailpit SMTP1025 and UI8025 on loopback only. FastAPI8000 and Next3000 are local development listeners. Development PostgreSQL credentials in Compose/template are deliberately non-secret fixtures; replace them before any deployment. Private `.env*` files (except the blank template) and uploads/databases/test artifacts are ignored by Git. Keep backups and reports private even when ignored.

Production settings reject insecure cookies, non-HTTPS public origins, HTTP allowed origins, wildcard/test backend hosts and the development database password. Set explicit backend hostnames, frontend public HTTPS origin, secure cookie configuration and a managed PostgreSQL psycopg URL. Next's server-only `BACKEND_URL` controls `/api` proxying. No OpenAI key belongs in Vercel frontend settings. No Supabase service is used.

## Providers

Frontend can build for Vercel or any normal Next.js host. Backend runs `uvicorn app.main:app --host 0.0.0.0 --port <provider-port> --no-access-log` behind TLS and trusted ingress. Use a standard PostgreSQL service with required schema/role permissions, backups and connection limits. Each backend process keeps up to 15 pooled connections open, and every running assistant message, resume or approval opens two more, so allow for 45 per process. Official LangGraph checkpoint setup and Alembic migrations are separate controlled release steps. Do not use unrestricted schema-creation privileges in the regular production request role after bootstrap.

Mail recovery uses SMTP; development uses a local Mailpit sink, production uses configured SMTP with STARTTLS. Recovery mail is sent from a thread in the API process after the response, so it needs a host that keeps running between requests, and a restart loses mail not yet sent. This is not an outbox/job system and should be load/reliability reviewed before public use. Remove any public access to Mailpit. No production deployment is authorized by these instructions.

## Checks and backups

Run Ruff, Pytest with real PostgreSQL integration, frontend Vitest, strict TypeScript, Next production build, and Playwright critical flows. Run `alembic check` to identify drift. CI describes these jobs but successful local checks do not attest that GitHub CI actually ran.

Use `pg_dump` for logical backups under a restricted OS account/secret manager, and test restoration into a **new** database before relying on it. Do not put credentials in shell history, command arguments, Git or shared logs; use PostgreSQL's secure connection facilities/managed secrets. Never restore over an occupied destination without explicit approval. Protect conversation/checkpoint/approval/audit data along with financial tables. Schedule retention/expiry cleanup and monitor storage/latency/errors before public operation; an automated backup/cleanup scheduler is not part of the current implementation.

## Known readiness limits

See parity register and progress record. Independent security/accessibility review, full load testing, external SMTP delivery, real-provider model quality/cost testing, production secret/host/provider configuration, and actual production migration have not been certified. There is no claim that this repository is ready to accept arbitrary public traffic merely because the build succeeds.
