"""MCP tools for the Home Expense V3 app (stdio transport).

Read tools are always available. Write tools are only registered when
HOME_EXPENSE_MCP_WRITES=1. Money is passed as decimal strings, e.g. "1250.50".
Edits to existing records need the record's current `version` (returned by the read tools);
a stale version is rejected by the backend instead of overwriting newer data.
"""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .client import HomeExpenseClient, Settings

Period = Annotated[
    str | None, Field(description="Accounting month as YYYY-MM. Defaults to the current month.")
]


def create_server(client: HomeExpenseClient, writes: bool) -> FastMCP:
    mcp = FastMCP("home-expense")
    get = lambda path, **params: client.request("GET", path, params=params)  # noqa: E731

    # ---- Read tools -------------------------------------------------------------------------
    @mcp.tool()
    def get_catalog() -> Any:
        """List expense categories/subcategories and staff roles with their ids."""
        return get("/catalog")

    @mcp.tool()
    def get_dashboard() -> Any:
        """Summary of the current month: totals, alerts and highlights."""
        return get("/dashboard")

    @mcp.tool()
    def get_report(period: Period = None) -> Any:
        """Full monthly report: expenses, staff salaries and totals."""
        return get("/reports", period=period)

    @mcp.tool()
    def get_report_details(category: str, period: Period = None) -> Any:
        """Breakdown of one category (use "Household Help" for salaries)."""
        return get("/reports/details", category=category, period=period)

    @mcp.tool()
    def get_annual_report(year: int) -> Any:
        """Total spend for each month of a calendar year."""
        return get("/reports/annual", year=year)

    @mcp.tool()
    def list_report_years() -> Any:
        """Years that have any recorded expenses or salaries."""
        return get("/reports/years")

    @mcp.tool()
    def list_expenses(period: Period = None) -> Any:
        """Expense lines for a month, including each line's version."""
        return get("/expenses", period=period)

    @mcp.tool()
    def list_staff(period: Period = None) -> Any:
        """Household staff for a month with salary, absences and advances."""
        return get("/staff", period=period)

    @mcp.tool()
    def get_staff_history(staff_id: str) -> Any:
        """Month-by-month salary history for one staff member (use `identity` from list_staff)."""
        return get(f"/staff/{staff_id}/history")

    @mcp.tool()
    def get_staff_attendance(staff_id: str, period: Period = None) -> Any:
        """Absence records for one staff member."""
        return get(f"/staff/{staff_id}/attendance", period=period)

    @mcp.tool()
    def get_attendance_trend(role: str) -> Any:
        """Absence counts per month (last six months) for everyone in a staff role."""
        return get("/attendance/trend", role=role)

    @mcp.tool()
    def list_advances(staff_id: str) -> Any:
        """Salary advances given to one staff member."""
        return get(f"/staff/{staff_id}/advances")

    @mcp.tool()
    def list_obligations(include_paid: bool = False) -> Any:
        """Unpaid bills and salary obligations; set include_paid to also see paid ones."""
        return get("/obligations", include_paid=include_paid)

    if not writes:
        return mcp

    # ---- Write tools (opt-in) ---------------------------------------------------------------
    @mcp.tool()
    def set_expense(subcategory_id: str, amount: str, version: int | None = None) -> Any:
        """Set (replace) the current month's amount for a subcategory. Not an increment.

        Pass `version` when changing an existing line to avoid overwriting newer edits.
        """
        return client.request(
            "PUT",
            f"/expenses/{subcategory_id}",
            json={"amount": amount, **({"version": version} if version else {})},
        )

    @mcp.tool()
    def remove_expense(expense_id: str, version: int, confirm_scope: bool = False) -> Any:
        """Remove an expense line. For utilities this also removes all unpaid periods, so
        confirm_scope must be true, and only after the user has agreed."""
        return client.request(
            "DELETE",
            f"/expenses/{expense_id}",
            params={"version": version, "confirm_scope": confirm_scope},
        )

    @mcp.tool()
    def add_staff(name: str, role_id: str, salary: str) -> Any:
        """Add a staff member with a monthly base salary (role ids come from get_catalog)."""
        return client.request(
            "POST", "/staff", json={"name": name, "role_id": role_id, "salary": salary}
        )

    @mcp.tool()
    def set_staff_salary(staff_month_id: str, salary: str, version: int) -> Any:
        """Change a staff member's salary for a month (id and version from list_staff)."""
        return client.request(
            "PUT", f"/staff-months/{staff_month_id}", json={"salary": salary, "version": version}
        )

    @mcp.tool()
    def remove_staff_month(staff_month_id: str, version: int, confirm_scope: bool = False) -> Any:
        """Remove a staff month and all linked obligations (including paid). confirm_scope must
        be true, and only after the user has agreed."""
        return client.request(
            "DELETE",
            f"/staff-months/{staff_month_id}",
            params={"version": version, "confirm_scope": confirm_scope},
        )

    @mcp.tool()
    def add_advance(staff_id: str, amount: str, note: str = "") -> Any:
        """Record a salary advance (amount must be greater than zero)."""
        return client.request(
            "POST", f"/staff/{staff_id}/advances", json={"amount": amount, "note": note}
        )

    @mcp.tool()
    def update_advance(advance_id: str, amount: str, version: int, note: str = "") -> Any:
        """Edit an existing advance (version from list_advances)."""
        return client.request(
            "PUT",
            f"/advances/{advance_id}",
            json={"amount": amount, "note": note, "version": version},
        )

    @mcp.tool()
    def remove_advance(advance_id: str, version: int) -> Any:
        """Delete a salary advance."""
        return client.request("DELETE", f"/advances/{advance_id}", params={"version": version})

    @mcp.tool()
    def pay_obligation(obligation_id: str, version: int) -> Any:
        """Mark a bill or salary obligation as paid (id and version from list_obligations)."""
        return client.request(
            "POST", f"/obligations/{obligation_id}/pay", json={"version": version}
        )

    @mcp.tool()
    def dismiss_alert(alert_id: str) -> Any:
        """Dismiss a dashboard alert."""
        return client.request("POST", f"/alerts/{alert_id}/dismiss")

    return mcp


def main() -> None:
    settings = Settings.from_env()
    client = HomeExpenseClient(settings)
    try:
        create_server(client, settings.writes).run(transport="stdio")
    finally:
        client.close()


if __name__ == "__main__":
    main()
