# Home Expense Calculator V3

Next.js/React/TypeScript frontend, Python/FastAPI backend, normalized PostgreSQL and a LangGraph assistant with explicit approval for financial writes. **Under active implementation:** read [PROGRESS.md](PROGRESS.md) before relying on feature/readiness claims. V2 remains at `../home-expense/`; this project never replaces its SQLite database or hxcal.com.

## Daily development — Windows, macOS and Linux

From **`home-expense-v3/`** (the folder containing this README and the root `package.json`):

```sh
npm run dev
```

Start Docker Desktop first (or Docker Engine on Linux). The command checks the existing virtual environment/dependencies and ports3000/8000, starts **only PostgreSQL and Mailpit in Docker**, waits up to90 seconds for Compose readiness, verifies the configured PostgreSQL connection, and runs both native servers concurrently:

- Next.js with hot reload: **http://localhost:3000**
- FastAPI/Uvicorn with reload: **http://127.0.0.1:8000**
- Local Mailpit inbox: **http://localhost:8025**

Next proxies `/api/*` to FastAPI; session cookies and CSRF stay on the frontend origin. Logs are prefixed `[web]` and `[api]`. If either server exits, the other is stopped. The command reuses `backend/.venv` and the backend's existing environment loader; it never installs Python/packages, overwrites `.env`, applies migrations, or seeds data. No virtual-environment activation is needed. The root Node package is development tooling only; frontend/backend production commands stay separate.

**Stop:** press **Ctrl+C** in that terminal and wait for it to return. Windows `npm.cmd` may ask `Terminate batch job (Y/N)?`; answer `Y`. Both native process trees are stopped, including reload workers. Docker services stay running for the next session. To stop those too:

```sh
npm run services:stop
```

This stops containers without removing the PostgreSQL volume or records. Never use `docker compose down -v` as a routine shutdown. On Windows, the existing WatchFiles dependency restarts only the owned no-window backend worker; this avoids Uvicorn's console-wide reload signal stopping Next/npm. Windows process-tree termination is used for worker cleanup; macOS/Linux use normal Uvicorn reload and signals. No extra visible terminal is opened.

## First-time setup

Requirements: Node22+, npm, Docker Compose v2 supporting `up --wait`, and an existing compatible Python3.12/3.13 installation. Use uv to install backend dependencies **only if** `backend/.venv` does not already exist. This checkout already has a usable environment; do not recreate it or download Python for daily development.

```sh
npm ci
npm --prefix frontend ci
# Only when backend/.venv is missing; use an already installed compatible Python:
uv sync --project backend --python 3.12 --no-python-downloads
```

If Python is not installed, install a supported version deliberately before running uv; startup does not download one. An existing environment can be synchronized with `uv sync --project backend --frozen --no-python-downloads` when you intentionally need to update its installed dependencies.

Copy `.env.example` to `.env` **only if `.env` does not exist**, then review it. PowerShell: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`. Never overwrite an existing private file. Keep the existing server-only key/environment configuration; no secret is read into the frontend or printed by the launcher.

Initialize the existing database migrations/checkpoints explicitly on first setup (or run the migration command after intentional schema changes):

```sh
docker compose up -d --wait --wait-timeout 90 postgres mailpit
npm run db:migrate
npm run db:checkpoints
npm run dev
```

These helpers use `backend/.venv/Scripts/python.exe` on Windows and `backend/.venv/bin/python` on macOS/Linux, with backend working directory. They run the existing Alembic/checkpoint commands unchanged. There is no destructive reset or automatic import. See [DEMO.md](DEMO.md) for optional synthetic data. V2 remains separate on4173.

### Troubleshooting

- **Docker command/daemon unavailable:** start Docker Desktop/Engine and run `docker compose version` and `docker info`. The launcher stops before starting native servers if Compose fails. First use may pull the configured container images; no Python download runs.
- **Readiness timeout:** inspect `docker compose ps` and `docker compose logs --tail 50 postgres mailpit`. Confirm ports5433/1025/8025 are free. Restart with `npm run dev`; partial startup may leave containers running, which is safe to inspect or stop using `npm run services:stop`.
- **Port3000/8000 occupied:** stop the old V3 terminal/process first. Startup refuses to kill unrelated processes or silently choose another port. `BACKEND_URL` and origin defaults expect the documented ports.
- **Missing root module / frontend dependencies:** run `npm ci` in V3 and `npm --prefix frontend ci` as needed. Never run `npm install` or recreate Python automatically on startup.
- **Missing/broken Python environment:** reuse a working compatible `backend/.venv`; virtual environments copied from another OS are not portable. On a new machine create it using the first-time setup above. If `uv` tries to download Python, use an installed interpreter explicitly and keep `--no-python-downloads`.
- **Configured database connection fails:** privately review `DATABASE_URL` in V3 `.env`; it must target the local V3 PostgreSQL instance (default port5433), not V2/production. A container's healthy status does not guarantee a custom connection URL is correct. Do not paste secrets or raw connection errors into shared logs.
- **Missing tables/revisions:** stop native servers and run `npm run db:migrate`; initialize AI checkpoint tables using `npm run db:checkpoints`. Startup deliberately does not apply migrations.
- **PowerShell blocks npm.ps1:** use `npm.cmd run dev` (and `npm.cmd` for other npm commands); no `.bat` launchers are needed.
- **Permission-restricted caches:** use a writable npm/uv cache. PowerShell: `$env:npm_config_cache="$PWD/.cache/npm"`; shell: `export npm_config_cache="$PWD/.cache/npm"`. Docker sockets may need the normal desktop user/outside-sandbox execution.
- **Environment/config changes:** restart `npm run dev` after editing `.env` or launcher configuration. Source edits reload automatically. Do not run a production build against the same `.next` directory while the dev server is running.

Actual startup/reload/shutdown verification was performed on Windows; macOS/Linux interpreter paths and shell quoting have automated coverage, but were not manually exercised on those operating systems here. Production deployment does not use this launcher or expose Mailpit; see [docs/OPERATIONS.md](docs/OPERATIONS.md).

## OpenAI key

Private **`home-expense-v3/.env`**, not `frontend/.env` or `.env.example`:

```dotenv
OPENAI_API_KEY=your_real_key_here
OPENAI_MODEL=gpt-4.1-mini
```

The Python settings loader can also read the private sibling V2 `.env` as a fallback; the V3 `.env` overrides that file, and shell variables override both. It never reads keys from `.env.example`. Do not copy a template's blank `OPENAI_API_KEY=` over a configured fallback unless you intend to disable it. No key is required for ordinary finance features. Restart the backend after changes. Never share/commit `.env`, tokens, database dumps or private migration reports. `OPENAI_API_KEY` must never use a `NEXT_PUBLIC_` prefix.

Model calls send only selected household tool results; conversation text and the relevant records are processed by the configured OpenAI API. Model text is not authoritative accounting data. Previews, balances and calculations come from backend services. All financial writes require the separate Approve control; a chat message saying “yes” cannot replace that control.

## Checks

Launcher checks: `npm run test:dev`. Root dependency audit: `npm audit`. Application regression commands below remain separate from startup.

```powershell
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\ruff.exe format --check app tests
$env:TEST_DATABASE_URL = 'postgresql+psycopg://home_expense:local-development-only@127.0.0.1:5433/home_expense_v3'
# Test fixtures create/remove their own random test_* schemas, never application tables.
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# If Windows temp ACLs conflict, pass --basetemp with a new path inside ../.cache/.
.\.venv\Scripts\python.exe -m alembic check
cd ../frontend
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
# With backend and frontend running; creates synthetic V3 QA accounts:
npx.cmd playwright test
```

Install matching Playwright Chromium if absent: `npx.cmd playwright install chromium`. Python integration tests use real PostgreSQL, not SQLite substitutes. Model responses are mocked for deterministic workflow tests; that does not verify real provider access, model behavior or costs. Current verification and known gaps are recorded in `PROGRESS.md`.

## V2 migration

From backend, review first (no source or destination writes):

```powershell
.\.venv\Scripts\python.exe -m app.migrate_v2 ../../home-expense/data/household.sqlite
```

Private results: `migration-reports/v2-review.json` (Git-ignored). Resolve inconsistencies before any import. An explicit `--apply` imports into a new local `*_v3` PostgreSQL destination in one transaction, refuses existing destination accounts and reconciles period totals/unpaid balances. Source SQLite is opened read-only. Login sessions, reset tokens and the unsafe local mail sink are deliberately excluded; legacy password hashes upgrade to Argon2id on a successful login. Migration does not invent missing payment timestamps or merge duplicate salary rows. See [docs/MIGRATION.md](docs/MIGRATION.md).

## Architecture and implementation references

- [Architecture](docs/ARCHITECTURE.md)
- [Parity and financial decisions](docs/PARITY-AND-RISKS.md)
- [AI workflows](docs/AI.md)
- [Operations and deployment preparation](docs/OPERATIONS.md)
- [Original business requirements](docs/ORIGINAL-BUSINESS-SPEC.md)
- [V3 brief](docs/V3-REQUIREMENTS.md)

No deployment has been performed. “Production-ready” remains a review outcome, not a label conferred by a passing local build.
