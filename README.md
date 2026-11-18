# 💰 Household Expense Tracker — Version 3

A full-stack expense tracking platform for managing household finances. Manage **monthly expenses**, **household help salaries**, **advances**, **absences**, **unpaid bills**, and **detailed reports** in one place.

Version 3 combines a **Next.js / React / TypeScript** frontend, a **Python / FastAPI** backend, **PostgreSQL**, and an integrated **LangGraph assistant powered by OpenAI**. Ask questions about your finances and review proposed changes before approving them.

---

## 🆕 What's New in Version 3

- **Dedicated Python backend:** FastAPI, Pydantic validation, SQLAlchemy, and Alembic migrations.
- **Normalized PostgreSQL records:** household-scoped access, decimal financial calculations, and transactional updates.
- **Integrated financial assistant:** household queries, comparisons, and proposals using the same services as the app.
- **Explicit approval controls:** inspect exact changes and salary consequences before approving or cancelling.
- **Persistent AI workflows:** PostgreSQL-backed LangGraph checkpoints support interrupted conversations and resumption.
- **Safer retries:** version checks, row locks, and idempotent action receipts protect against stale proposals and repeated execution.
- **Updated interface:** Tailwind CSS, reusable UI components, Recharts visualizations, and responsive navigation.
- **Independent authentication:** Python-managed sessions, Argon2id password hashing, CSRF protection, and email recovery.

V3 runs independently of Supabase, Chakra UI, Google Sheets, and Chatling, which appeared in the earlier version's README.

---

## 🌐 Run Locally

**V3 has been implemented and tested locally; it has not been deployed.** The earlier [hxcal.com website](https://www.hxcal.com/) is a separate deployment and does not represent this V3 code.

After completing first-time setup, start Docker Desktop or Docker Engine and run:

```sh
npm run dev
```

- **Web app:** http://localhost:3000
- **Backend API docs:** http://127.0.0.1:8000/docs
- **Local password-recovery inbox:** http://localhost:8025

The launcher starts PostgreSQL and Mailpit in Docker, then runs Next.js and FastAPI locally with hot reload. Press **Ctrl+C** to stop the app servers. Run `npm run services:stop` to stop the containers while retaining database records.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js App Router, React 19, TypeScript, Tailwind CSS, Radix UI primitives, Lucide icons |
| Charts | Recharts |
| Backend | Python 3.12/3.13, FastAPI, Pydantic, Uvicorn |
| Database | PostgreSQL 17, SQLAlchemy, psycopg, Alembic |
| Authentication | Argon2id, cookie sessions, CSRF protection, SMTP recovery |
| AI assistant | LangGraph, LangChain OpenAI integration, PostgreSQL checkpoints |
| Development | Docker Compose, Mailpit, npm, uv |
| Verification | Pytest, Ruff, Vitest, TypeScript, Playwright, GitHub Actions workflow |

---

## ✅ Features

### 👥 Authentication & Profiles

- Email/password signup and login with household-scoped records.
- Server-managed sessions and protected mutations.
- Email password reset with session revocation.
- Profile and avatar management.

### 📊 Expense Tracking

- Track monthly expenses by **category** and **subcategory**.
- Review household help, utility bills, and other household spending.
- Replace existing monthly amounts through the normal expense form; AI proposals distinguish replacement from adding an increment.
- Keep financial calculations in the backend using decimal amounts.

### 📅 Household Help, Attendance & Salaries

- Add staff by name, role, and monthly base salary.
- Record absences with an optional salary deduction and review attendance history.
- Calculate deductions using the selected month's actual calendar days.
- View base salary, deductible absences, advances, and remaining salary separately.
- Review individual salary history and manage monthly staff records.

### 💵 Salary Advances

- Record advances against a lasting staff identity.
- Include recorded advances when calculating remaining salary, clamped at zero.
- Advances accumulate across dates; they do not automatically reset or settle each month.

### 📦 Bills & Payment Tracking

- Track household help and utility obligations, with paid and unpaid views.
- Review outstanding totals and payment aging summaries.
- Mark obligations paid without removing the underlying expense from reports.
- Preserve original obligation amounts after later expense, salary, attendance, or advance edits.

### 📈 Reports & Charts

- Review monthly spending by year, category, and subcategory.
- Explore interactive dashboard drilldowns and report selections.
- Compare periods and review staff salary and attendance history.

### 🚨 Alerts

- Flag spending increases greater than **15%** when the previous month's spending is positive.
- Highlight staff with **more than two absences** in a month.
- Review and dismiss alerts from the dashboard.

### 🤖 Integrated AI Assistant

- Ask household finance questions and compare periods in natural language.
- Prepare expense updates, staff creation, salary changes, advances, attendance edits, and bill payments.
- Review **before/after values**, affected records, and salary or payment consequences.
- Approve or cancel through dedicated controls; typing “yes” in chat does not authorize a financial write.
- Apply approved compound changes atomically, with up to eight actions per proposal.
- Resume persisted conversations and pending approvals; expired or stale proposals require renewed review.
- Use ordinary finance features without an OpenAI key. Chat requires a private backend key and sends selected household context to the configured provider.

---

## 🚀 First-Time Setup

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

---

## 🧪 Testing & Verification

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

---

## 📂 Project Structure

```text
backend/             FastAPI routes, financial services, AI workflows, migrations, tests
frontend/            Next.js interface, charts, chat, approval cards, component/browser tests
scripts/             Local development launcher and Python command helpers
docs/                Architecture, AI, migration, operations, and verification notes
.github/workflows/   Automated verification workflow
compose.yaml         Local PostgreSQL and Mailpit services
```

## 📚 Documentation

- [Development & Troubleshooting](DEVELOPMENT.md)
- [Local Demo](DEMO.md)
- [Architecture](docs/ARCHITECTURE.md)
- [AI Workflows & Approval Design](docs/AI.md)
- [Financial Rules & Compatibility](docs/PARITY-AND-RISKS.md)
- [V2 Migration](docs/MIGRATION.md) — read-only review first; imports require an explicit apply command.
- [Operations & Deployment Preparation](docs/OPERATIONS.md)
- [Implementation Record](PROGRESS.md)

Current limits include no automatic month rollover, recurring bills, advance settlement, shared-household roles, partial payments, or payment undo. Review the documented financial rules before importing data or relying on the app for public use.
