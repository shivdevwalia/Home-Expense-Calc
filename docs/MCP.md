# MCP server: let AI agents use the app

`mcp-server/` is a [Model Context Protocol](https://modelcontextprotocol.io) server. It lets agents such as Claude Code, Claude Desktop or Cursor read and (optionally) change household data in this app.

It is a thin client of the existing REST API. It signs in as a normal app account, so household scoping, validation, version checks, CSRF/origin rules and idempotency all still apply. It never touches the database directly.

## Setup

1. Start the app (`npm run dev`) and create or choose an account. Use a dedicated account for agents.
2. Set credentials in your shell (never commit them):

   ```sh
   export HOME_EXPENSE_EMAIL=you@example.com
   export HOME_EXPENSE_PASSWORD='your password'
   # PowerShell: $env:HOME_EXPENSE_EMAIL = "you@example.com"
   ```

3. Install the server's dependencies once: `uv sync --project mcp-server`
4. Open the repo in Claude Code. The committed `.mcp.json` registers the `home-expense` server (Claude Code asks you to approve it the first time). For other clients, run the same command: `uv run --project mcp-server home-expense-mcp`.

## Read-only by default

Writes are off unless `HOME_EXPENSE_MCP_WRITES=1` is set. Then the agent can set expenses, add staff, record advances, pay obligations and dismiss alerts. Edits to existing records require the record's `version`, so an agent working from stale data is rejected rather than overwriting newer changes. Removing expenses or staff months additionally requires `confirm_scope=true`; agents are told to confirm with the user first.

## Tools

Read: `get_catalog`, `get_dashboard`, `get_report`, `get_report_details`, `get_annual_report`, `list_report_years`, `list_expenses`, `list_staff`, `get_staff_history`, `get_staff_attendance`, `get_attendance_trend`, `list_advances`, `list_obligations`.

Write (opt-in): `set_expense`, `remove_expense`, `add_staff`, `set_staff_salary`, `remove_staff_month`, `add_advance`, `update_advance`, `remove_advance`, `pay_obligation`, `dismiss_alert`.

Not exposed yet: attendance edits and the built-in LangGraph assistant (`/api/ai`), which has its own approval flow and needs an OpenAI key.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOME_EXPENSE_EMAIL`, `HOME_EXPENSE_PASSWORD` | required | Account the agent acts as |
| `HOME_EXPENSE_API_URL` | `http://127.0.0.1:8000/api` | Backend API root |
| `HOME_EXPENSE_ORIGIN` | `http://localhost:3000` | Must be in the backend's `ALLOWED_ORIGINS` |
| `HOME_EXPENSE_MCP_WRITES` | `0` | Set `1` to enable write tools |

## Security notes

- The agent has the full access of the account it signs in as. Prefer a dedicated account, and keep writes off unless needed.
- Data returned by tools enters the agent's context. Treat note fields and names as untrusted text.
- For a deployed backend, add the MCP origin to `ALLOWED_ORIGINS` and use HTTPS URLs.

## Development

```sh
cd mcp-server
uv sync
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```
