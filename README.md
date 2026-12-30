# Household Expense & Workforce Tracker

Manage household spending, staff salaries, attendance, advances, and unpaid bills, with an AI assistant that prepares changes for human review.

The current V3 implementation uses **Next.js, TypeScript, FastAPI, PostgreSQL, and LangGraph**. Its central engineering concern is making conversational changes follow the same accounting rules and access boundaries as ordinary form submissions.

**Status:** V3 runs locally and has not been deployed. Earlier hosted versions, including hxcal.com and the repository's older homepage link, do not represent this code.

## Engineering highlights

- **Shared financial services:** UI requests and assistant actions use the same household-scoped Python services and decimal calculations.
- **Explicit approval:** proposals show affected records and before/after values. Dedicated controls authorize writes; conversational confirmation does not.
- **Revalidation and retries:** canonical proposal digests, expiry, version checks, locks, transactional execution, and action receipts guard against stale approvals and duplicate execution.
- **Durable workflows:** PostgreSQL-backed LangGraph checkpoints support interrupted conversations and resumption.
- **Independent authentication:** server-managed sessions, Argon2id hashing, CSRF protection, and email recovery.

Read the [engineering overview](docs/ENGINEERING-OVERVIEW.md) for a short architecture walkthrough and links to the implementation.

## Product scope

Track monthly expenses and category reports; manage staff identities, salaries, absences, and advances; review outstanding obligations and record payments. The assistant supports scoped questions, period comparisons, and proposals for supported financial operations.

Important accounting rules are explicit: salary deductions use the selected month's calendar days; advances accumulate across dates; original obligation amounts survive later record edits. See [financial rules and tradeoffs](docs/PARITY-AND-RISKS.md).

Ordinary finance features work without an OpenAI key. Chat requires a private backend key and sends selected household context to the configured provider.

## Use with AI agents (MCP)

An optional MCP server in `mcp-server/` lets agents such as Claude Code query the app, with write access off by default. See [docs/MCP.md](docs/MCP.md).

## Stack

| Layer | Technologies |
| --- | --- |
| Interface | Next.js, React 19, TypeScript, Tailwind CSS, Radix UI, Recharts |
| API and domain | Python 3.12/3.13, FastAPI, Pydantic, SQLAlchemy |
| Persistence | PostgreSQL 17, psycopg, Alembic |
| Assistant | LangGraph, LangChain OpenAI integration, PostgreSQL checkpoints |
| Local development | Docker Compose, Mailpit, npm, uv |
| Verification source | Pytest, Ruff, Vitest, TypeScript, Playwright, GitHub Actions |

## First-time setup

Requirements: **Node.js 22+**, **Python 3.12 or 3.13**, **uv**, and **Docker Compose v2** supporting `up --wait`.

```sh
git clone https://github.com/shivdevwalia/Home-Expense-Calc.git
cd Home-Expense-Calc
npm ci
npm --prefix frontend ci
uv sync --project backend --frozen --python 3.12 --no-python-downloads
```

Use an installed compatible Python interpreter. On an existing checkout, reuse `backend/.venv`; see the [development guide](DEVELOPMENT.md) before changing its environment.

Create `.env` from `.env.example` **only if `.env` does not already exist**:

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```sh
# macOS / Linux
cp .env.example .env
```

Review the local configuration, start Docker, and initialize the database:

```sh
docker compose up -d --wait --wait-timeout 90 postgres mailpit
npm run db:migrate
npm run db:checkpoints
npm run dev
```

For chat, set `OPENAI_API_KEY` in the private root `.env` and restart the backend. `OPENAI_MODEL` defaults to `gpt-4.1-mini`. Keep keys server-side; never use a `NEXT_PUBLIC_` variable for secrets.

The launcher does not install dependencies, run migrations, or seed records automatically. See [DEMO.md](DEMO.md) for optional synthetic demo data and [DEVELOPMENT.md](DEVELOPMENT.md) for platform-specific commands and troubleshooting.


## Testing and verification

```sh
# Development launcher tests
npm run test:dev

# Frontend component tests and TypeScript
npm --prefix frontend test
npm --prefix frontend run typecheck
```

From `backend/`, after installing dependencies:

```sh
uv run ruff check app tests
uv run ruff format --check app tests
uv run pytest -q
```

Backend integration tests require real local PostgreSQL and an explicitly configured `TEST_DATABASE_URL`; they use disposable test schemas. Browser workflows use Playwright. See the [development guide](DEVELOPMENT.md) for database, build, and browser verification commands.

Deterministic assistant tests use model stand-ins. Separate sampled live-provider results are documented in [Live AI Verification](docs/LIVE-AI-VERIFICATION.md). Public deployment, independent security/accessibility review, load testing, and backup restoration checks remain separate readiness steps; see [Readiness](docs/READINESS.md).

## Repository map

```text
backend/             API, financial services, assistant, migrations, tests
frontend/            Interface, charts, chat, approval cards, browser tests
mcp-server/          Optional MCP server for AI agents
scripts/             Development launcher and Python command helpers
docs/                Architecture, financial rules, operations, verification
.github/workflows/   Automated verification configuration
compose.yaml         Local PostgreSQL and Mailpit
```

## Further reading

- [Engineering overview](docs/ENGINEERING-OVERVIEW.md)
- [Development and troubleshooting](DEVELOPMENT.md)
- [Synthetic local demo](DEMO.md)
- [AI workflow and approval design](docs/AI.md)
- [MCP server for AI agents](docs/MCP.md)
- [Architecture decisions](docs/ARCHITECTURE.md)
- [Financial rules and compatibility](docs/PARITY-AND-RISKS.md)
- [V2 migration](docs/MIGRATION.md)
- [Operations](docs/OPERATIONS.md) and [readiness](docs/READINESS.md)
- [Implementation record](PROGRESS.md)

## Current limits

No automatic month rollover, recurring bills, advance settlement, shared-household roles, partial payments, or payment undo. Independent security and accessibility review, load testing, backup restoration, and public deployment remain separate readiness work. Historical local verification notes do not establish current CI status or production readiness.
