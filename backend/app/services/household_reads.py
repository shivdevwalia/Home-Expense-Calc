"""Set-based reads shared by the dashboard, staff list and reports: one query for many rows."""

from calendar import monthrange

from sqlalchemy import func, literal, or_, select, true

from app.models.tables import Absence, Advance, Expense, Staff, StaffMonth
from app.services.finance import ZERO, salary_result


def month_salaries(db, scope, months, period, until):
    """The salary calculation of many StaffMonth rows of one period, by staff id."""
    ids = [month.staff_id for month in months]
    if not ids:
        return {}
    absent = (
        select(
            Absence.staff_id,
            func.count().label("days"),
            func.count().filter(Absence.deduct).label("deductible"),
        )
        .where(
            Absence.household_id == scope,
            Absence.staff_id.in_(ids),
            Absence.day >= period,
            Absence.day < until,
        )
        .group_by(Absence.staff_id)
        .subquery()
    )
    advanced = (
        select(Advance.staff_id, func.sum(Advance.amount).label("total"))
        .where(Advance.household_id == scope, Advance.staff_id.in_(ids))
        .group_by(Advance.staff_id)
        .subquery()
    )
    rows = {
        row.id: row
        for row in db.execute(
            select(Staff.id, absent.c.days, absent.c.deductible, advanced.c.total)
            .outerjoin(absent, absent.c.staff_id == Staff.id)
            .outerjoin(advanced, advanced.c.staff_id == Staff.id)
            .where(Staff.household_id == scope, Staff.id.in_(ids))
        )
    }
    return {
        month.staff_id: salary_result(
            month.salary,
            period,
            rows[month.staff_id].days or 0,
            rows[month.staff_id].deductible or 0,
            rows[month.staff_id].total or ZERO,
        )
        for month in months
    }


def period_parts(db, scope, periods):
    """(expenses, active salaries, has records) of each period."""
    spent = (
        select(Expense.period, func.sum(Expense.amount), literal("expenses"))
        .where(Expense.household_id == scope, Expense.period.in_(periods))
        .group_by(Expense.period)
    )
    paid = (
        select(StaffMonth.period, func.sum(StaffMonth.salary), literal("salaries"))
        .where(
            StaffMonth.household_id == scope,
            StaffMonth.period.in_(periods),
            StaffMonth.active.is_(True),
        )
        .group_by(StaffMonth.period)
    )
    amounts = {(period, kind): amount for period, amount, kind in db.execute(spent.union_all(paid))}
    return {
        period: (
            amounts.get((period, "expenses"), ZERO),
            amounts.get((period, "salaries"), ZERO),
            (period, "expenses") in amounts or (period, "salaries") in amounts,
        )
        for period in periods
    }


def carried_salaries(db, scope, periods):
    """Salaries carried into each period: every person's latest month at or before it.

    Unlike period_parts, a person counts even with no row for the period itself.
    """
    sums = []
    for period in periods:
        end = period.replace(day=monthrange(period.year, period.month)[1])
        latest = (
            select(StaffMonth.salary, StaffMonth.ended_on)
            .where(
                StaffMonth.household_id == scope,
                StaffMonth.staff_id == Staff.id,
                StaffMonth.period <= period,
                StaffMonth.employed_from <= end,
            )
            .order_by(StaffMonth.period.desc())
            .limit(1)
            .lateral()
        )
        sums.append(
            select(func.sum(latest.c.salary))
            .select_from(Staff)
            .join(latest, true())
            .where(
                Staff.household_id == scope,
                or_(latest.c.ended_on.is_(None), latest.c.ended_on >= end),
            )
            .scalar_subquery()
        )
    return [amount or ZERO for amount in db.execute(select(*sums)).one()]
