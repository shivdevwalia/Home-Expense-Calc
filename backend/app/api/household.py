from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select

from app.api.dependencies import service
from app.api.idempotency import WriteContext, write_context
from app.models.tables import Advance, Staff, StaffMonth
from app.schemas.household import (
    AdvanceInput,
    AttendanceInput,
    ExpenseInput,
    SalaryInput,
    StaffInput,
    VersionInput,
)
from app.services.household import HouseholdService, serial

router = APIRouter(tags=["household"])


def period_value(value: str | None, default: date) -> date:
    if value is None:
        return default
    try:
        result = datetime.strptime(value, "%Y-%m").date()
        if result.strftime("%Y-%m") != value:
            raise ValueError
        return result
    except ValueError:
        raise HTTPException(422, "Use an accounting month in YYYY-MM format") from None


@router.get("/catalog")
def catalog(s: HouseholdService = Depends(service, scope="function")):
    return s.catalog()


@router.get("/dashboard")
def dashboard(s: HouseholdService = Depends(service, scope="function")):
    return s.dashboard()


@router.get("/reports")
def report(period: str | None = None, s: HouseholdService = Depends(service, scope="function")):
    return s.report(period_value(period, s.period))


@router.get("/reports/years")
def years(s: HouseholdService = Depends(service, scope="function")):
    from app.models.tables import Expense

    periods = list(s.db.scalars(select(Expense.period).where(Expense.household_id == s.scope)))
    periods += list(
        s.db.scalars(select(StaffMonth.period).where(StaffMonth.household_id == s.scope))
    )
    return sorted({p.year for p in periods})


@router.get("/expenses")
def expenses(period: str | None = None, s: HouseholdService = Depends(service, scope="function")):
    return s.expenses(period_value(period, s.period))


@router.put("/expenses/{subcategory_id}")
def set_expense(
    subcategory_id: UUID,
    body: ExpenseInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        return s.set_expense(subcategory_id, body.amount, body.version)

    return write.run(operation)


@router.delete("/expenses/{identifier}")
def remove_expense(
    identifier: UUID,
    version: Annotated[int, Query(ge=1)],
    confirm_scope: bool = False,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        if not confirm_scope:
            raise HTTPException(
                422, "Confirm removal scope, including all unpaid periods for utilities"
            )
        s.remove_expense(identifier, version)
        return {"ok": True}

    return write.run(operation)


@router.get("/staff")
def staff(period: str | None = None, s: HouseholdService = Depends(service, scope="function")):
    return s.staff(period_value(period, s.period))


@router.post("/staff", status_code=201)
def create_staff(
    body: StaffInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        return s.add_staff(body.name, body.role_id, body.salary)

    return write.run(operation)


@router.put("/staff-months/{identifier}")
def salary(
    identifier: UUID,
    body: SalaryInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        s.update_salary(identifier, body.salary, body.version)
        return {"ok": True}

    return write.run(operation)


@router.delete("/staff-months/{identifier}")
def remove_staff(
    identifier: UUID,
    version: Annotated[int, Query(ge=1)],
    confirm_scope: bool = False,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        if not confirm_scope:
            raise HTTPException(
                422, "Confirm removal of all linked obligations, including paid ones"
            )
        s.remove_staff(identifier, version)
        return {"ok": True}

    return write.run(operation)


@router.get("/staff/{identity}/history")
def history(identity: UUID, s: HouseholdService = Depends(service, scope="function")):
    s.get(Staff, identity)
    return [
        serial({"period": x.period, "salary": x.salary, "active": x.active})
        for x in s.db.scalars(
            select(StaffMonth)
            .where(StaffMonth.household_id == s.scope, StaffMonth.staff_id == identity)
            .order_by(StaffMonth.period)
        )
    ]


@router.get("/staff/{identity}/attendance")
def attendance(
    identity: UUID,
    period: str | None = None,
    s: HouseholdService = Depends(service, scope="function"),
):
    return s.attendance(identity, {period_value(period, s.period)})


@router.put("/staff/{identity}/attendance")
def save_attendance(
    identity: UUID,
    body: AttendanceInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        s.set_attendance(identity, body)
        return {"ok": True}

    return write.run(operation)


@router.get("/staff/{identity}/advances")
def advances(identity: UUID, s: HouseholdService = Depends(service, scope="function")):
    return s.advances(identity)


@router.post("/staff/{identity}/advances", status_code=201)
def add_advance(
    identity: UUID,
    body: AdvanceInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        return s.save_advance(identity, body.amount, body.note)

    return write.run(operation)


@router.put("/advances/{identifier}")
def edit_advance(
    identifier: UUID,
    body: AdvanceInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        record = s.get(Advance, identifier)
        return s.save_advance(record.staff_id, body.amount, body.note, identifier, body.version)

    return write.run(operation)


@router.delete("/advances/{identifier}")
def remove_advance(
    identifier: UUID,
    version: Annotated[int, Query(ge=1)],
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        s.remove_advance(identifier, version)
        return {"ok": True}

    return write.run(operation)


@router.get("/obligations")
def obligations(
    include_paid: bool = False, s: HouseholdService = Depends(service, scope="function")
):
    return s.obligations(include_paid)


@router.post("/obligations/{identifier}/pay")
def pay(
    identifier: UUID,
    body: VersionInput,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        return s.pay(identifier, body.version)

    return write.run(operation)


@router.get("/reports/annual")
def annual(
    year: Annotated[int, Query(ge=1900, le=2200)],
    s: HouseholdService = Depends(service, scope="function"),
):
    return serial(
        [
            {"period": date(year, month, 1), "amount": s.period_total(date(year, month, 1))[0]}
            for month in range(1, 13)
        ]
    )


@router.get("/attendance/trend")
def attendance_trend(role: str, s: HouseholdService = Depends(service, scope="function")):
    from app.models.tables import Absence
    from app.services.household import shift_month

    periods = [shift_month(s.period, offset) for offset in range(-5, 1)]
    staff = [p for p in s.staff(s.period) if p["role"] == role]
    output = []
    for period in periods:
        counts = {"period": period.isoformat()}
        for person in staff:
            days = list(
                s.db.scalars(
                    select(Absence.day).where(
                        Absence.household_id == s.scope,
                        Absence.staff_id == UUID(person["identity"]),
                        Absence.day >= period,
                        Absence.day < shift_month(period, 1),
                    )
                )
            )
            counts[person["name"]] = len(days)
        output.append(counts)
    return {"people": [p["name"] for p in staff], "months": output}


@router.post("/alerts/{identifier}/dismiss")
def dismiss(
    identifier: UUID,
    s: HouseholdService = Depends(service, scope="function"),
    write: WriteContext = Depends(write_context, scope="function"),
):

    def operation():
        from app.models.tables import Alert

        record = s.get(Alert, identifier, lock=True)
        record.dismissed = True
        return {"ok": True}

    return write.run(operation)


@router.get("/reports/details")
def category_details(
    category: str,
    period: str | None = None,
    s: HouseholdService = Depends(service, scope="function"),
):
    from calendar import monthrange
    from decimal import Decimal

    from app.services.household import chart_slices

    selected = period_value(period, s.period)
    report = s.report(selected)
    grouped = {}
    if category == "Household Help":
        end = selected.replace(day=monthrange(selected.year, selected.month)[1])
        for person in report["staff"]:
            month = s.get(StaffMonth, UUID(person["id"]))
            if month.ended_on and month.ended_on < end:
                continue
            grouped[person["role"]] = grouped.get(person["role"], Decimal("0")) + Decimal(
                person["salary"]
            )
    else:
        for item in report["expenses"]:
            if item["category"] == category and Decimal(item["amount"]) > 0:
                grouped[item["subcategory"]] = Decimal(item["amount"])
    return serial(
        {"items": chart_slices(grouped), "subtotal": sum(grouped.values(), Decimal("0.00"))}
    )
