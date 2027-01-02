import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.tables import (
    Absence,
    Advance,
    Alert,
    AuditEvent,
    Category,
    Expense,
    Household,
    Obligation,
    Payment,
    Staff,
    StaffMonth,
    Subcategory,
    User,
)
from app.schemas.household import AttendanceInput
from app.services.finance import (
    ZERO,
    aging,
    calculate_salary,
    money,
    monthly_average,
    spending_increased,
)
from app.services.household_reads import carried_salaries, month_salaries, period_parts


def serial(value):
    if isinstance(value, (uuid.UUID, Decimal, date, datetime)):
        return str(value) if isinstance(value, (uuid.UUID, Decimal)) else value.isoformat()
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value


class HouseholdService:
    def __init__(self, db: Session, user: User, household: Household, *, as_of: date | None = None):
        self.db, self.user, self.household = db, user, household
        self.scope = household.id
        self.today = as_of or datetime.now(ZoneInfo(household.timezone)).date()
        self.period = self.today.replace(day=1)

    def lock(self):
        self.db.scalar(select(Household).where(Household.id == self.scope).with_for_update())

    def get(self, model, identifier, *, lock=False):
        query = select(model).where(model.household_id == self.scope, model.id == identifier)
        if lock:
            query = query.with_for_update()
        result = self.db.scalar(query)
        if result is None:
            raise HTTPException(404, "Record not found")
        return result

    def check_version(self, record, version):
        if record.version != version:
            raise HTTPException(409, "Record changed. Refresh and review the latest values.")

    def audit(self, action, record, before=None, after=None):
        self.db.add(
            AuditEvent(
                household_id=self.scope,
                user_id=self.user.id,
                action=action,
                record_id=record.id,
                before=serial(before),
                after=serial(after),
            )
        )

    def catalog(self):
        categories = self.db.scalars(
            select(Category).where(Category.household_id == self.scope).order_by(Category.name)
        ).all()
        children = {}
        for x in self.db.scalars(
            select(Subcategory)
            .where(Subcategory.household_id == self.scope)
            .order_by(Subcategory.name)
        ):
            children.setdefault(x.category_id, []).append({"id": str(x.id), "name": x.name})
        return [
            {"id": str(c.id), "name": c.name, "subcategories": children.get(c.id, [])}
            for c in categories
        ]

    def expenses(self, period):
        rows = self.db.execute(
            select(Expense, Subcategory.name, Category.name)
            .join(Subcategory, Expense.subcategory_id == Subcategory.id)
            .join(Category, Subcategory.category_id == Category.id)
            .where(Expense.household_id == self.scope, Expense.period == period)
            .order_by(Category.name, Subcategory.name)
        ).all()
        return [
            serial(
                {
                    "id": x.id,
                    "subcategory_id": x.subcategory_id,
                    "subcategory": sub,
                    "category": cat,
                    "amount": x.amount,
                    "period": x.period,
                    "version": x.version,
                }
            )
            for x, sub, cat in rows
        ]

    def set_expense(self, subcategory_id, amount, version=None):
        amount = money(amount)
        self.lock()
        sub = self.get(Subcategory, subcategory_id)
        category = self.get(Category, sub.category_id)
        if category.name == "Household Help":
            raise HTTPException(422, "Create a staff salary instead")
        record = self.db.scalar(
            select(Expense)
            .where(
                Expense.household_id == self.scope,
                Expense.subcategory_id == sub.id,
                Expense.period == self.period,
            )
            .with_for_update()
        )
        if record:
            self.check_version(record, version)
            before = {"amount": record.amount}
            record.amount, record.version = amount, record.version + 1
        else:
            if version is not None:
                raise HTTPException(409, "Expense no longer exists")
            before = None
            record = Expense(
                household_id=self.scope,
                subcategory_id=sub.id,
                period=self.period,
                amount=amount,
                recorded_on=self.today,
            )
            self.db.add(record)
            self.db.flush()
            if category.name == "Utilities":
                self.db.add(
                    Obligation(
                        household_id=self.scope,
                        subcategory_id=sub.id,
                        period=self.period,
                        label=sub.name,
                        amount=amount,
                    )
                )
        self.db.flush()
        self.audit("expense.set", record, before, {"amount": amount, "period": self.period})
        return {"id": str(record.id), "version": record.version}

    def remove_expense(self, identifier, version):
        self.lock()
        record = self.get(Expense, identifier, lock=True)
        self.check_version(record, version)
        sub = self.get(Subcategory, record.subcategory_id)
        if self.get(Category, sub.category_id).name == "Utilities":
            for obligation in self.db.scalars(
                select(Obligation).where(
                    Obligation.household_id == self.scope,
                    Obligation.subcategory_id == sub.id,
                    Obligation.paid_at.is_(None),
                    Obligation.removed_at.is_(None),
                )
            ):
                obligation.removed_at, obligation.version = (
                    datetime.now(UTC),
                    obligation.version + 1,
                )
        self.audit("expense.delete", record, {"amount": record.amount, "period": record.period})
        self.db.delete(record)

    def staff(self, period):
        records = self.db.execute(
            select(StaffMonth, Staff, Subcategory.name)
            .join(Staff, StaffMonth.staff_id == Staff.id)
            .join(Subcategory, Staff.role_id == Subcategory.id)
            .where(
                StaffMonth.household_id == self.scope,
                StaffMonth.period == period,
                StaffMonth.active.is_(True),
            )
            .order_by(Staff.name)
        ).all()
        months = [month for month, _, _ in records]
        results = month_salaries(self.db, self.scope, months, period, shift_month(period, 1))
        return [
            serial(
                {
                    "id": month.id,
                    "identity": staff.id,
                    "name": staff.name,
                    "role": role,
                    "salary": month.salary,
                    "period": month.period,
                    "version": month.version,
                    "calculation": asdict(results[staff.id]),
                }
            )
            for month, staff, role in records
        ]

    def staff_creation_context(self, name, role_id, amount):
        """Read-only validation shared by ordinary creation and AI approval previews."""
        amount = money(amount)
        name = name.strip()
        if not name:
            raise HTTPException(422, "Enter a staff name")
        role = self.get(Subcategory, role_id)
        if self.get(Category, role.category_id).name != "Household Help":
            raise HTTPException(422, "Choose a household help role")
        duplicate = self.db.scalar(
            select(Staff)
            .join(StaffMonth, StaffMonth.staff_id == Staff.id)
            .where(
                Staff.household_id == self.scope,
                Staff.role_id == role_id,
                Staff.normalized_name == name.casefold(),
                StaffMonth.period == self.period,
                StaffMonth.active.is_(True),
            )
        )
        if duplicate:
            raise HTTPException(409, "This person is already active in that role")
        # "meera" is the returning Meera. Older duplicates may exist: prefer the exact spelling.
        staff = self.db.scalar(
            select(Staff)
            .where(
                Staff.household_id == self.scope,
                Staff.role_id == role_id,
                Staff.normalized_name == name.casefold(),
            )
            .order_by(Staff.name != name, Staff.created_at, Staff.id)
            .limit(1)
        )
        if staff:
            name = staff.name
        month = (
            None
            if staff is None
            else self.db.scalar(
                select(StaffMonth).where(
                    StaffMonth.household_id == self.scope,
                    StaffMonth.staff_id == staff.id,
                    StaffMonth.period == self.period,
                )
            )
        )
        return name, role, amount, staff, month

    def add_staff(self, name, role_id, amount):
        self.lock()
        name, role, amount, staff, month = self.staff_creation_context(name, role_id, amount)
        if staff is None:
            staff = Staff(
                household_id=self.scope, role_id=role_id, name=name, normalized_name=name.casefold()
            )
            self.db.add(staff)
            self.db.flush()
        if month:
            # Safe documented constraint: retain monthly identity on same-month reactivation.
            month.active, month.ended_on, month.salary = True, None, amount
            month.version += 1
        else:
            month = StaffMonth(
                household_id=self.scope,
                staff_id=staff.id,
                period=self.period,
                salary=amount,
                active=True,
                employed_from=self.today,
            )
            self.db.add(month)
        self.db.flush()
        self.db.add(
            Obligation(
                household_id=self.scope,
                staff_month_id=month.id,
                period=self.period,
                label=role.name + " - " + name,
                amount=amount,
            )
        )
        self.audit("staff.create", month, after={"name": name, "salary": amount})
        return {"id": str(month.id), "identity": str(staff.id)}

    def update_salary(self, identifier, amount, version):
        amount = money(amount)
        self.lock()
        record = self.get(StaffMonth, identifier, lock=True)
        self.check_version(record, version)
        before = {"salary": record.salary}
        record.salary, record.version = amount, record.version + 1
        self.audit("staff.salary", record, before, {"salary": amount})

    def remove_staff(self, identifier, version):
        self.lock()
        record = self.get(StaffMonth, identifier, lock=True)
        self.check_version(record, version)
        record.active, record.ended_on, record.version = False, self.today, record.version + 1
        for obligation in self.db.scalars(
            select(Obligation).where(
                Obligation.household_id == self.scope,
                Obligation.staff_month_id == record.id,
                Obligation.removed_at.is_(None),
            )
        ):
            obligation.removed_at, obligation.version = datetime.now(UTC), obligation.version + 1
        self.audit("staff.deactivate", record, after={"active": False, "ended_on": self.today})

    def salary(self, staff_id, period):
        self.get(Staff, staff_id)
        month = self.db.scalar(
            select(StaffMonth).where(
                StaffMonth.household_id == self.scope,
                StaffMonth.staff_id == staff_id,
                StaffMonth.period == period,
            )
        )
        if not month:
            raise HTTPException(404, "No salary recorded for this month")
        flags = list(
            self.db.scalars(
                select(Absence.deduct).where(
                    Absence.household_id == self.scope,
                    Absence.staff_id == staff_id,
                    Absence.day >= period,
                    Absence.day < shift_month(period, 1),
                )
            )
        )
        advances = list(
            self.db.scalars(
                select(Advance.amount).where(
                    Advance.household_id == self.scope, Advance.staff_id == staff_id
                )
            )
        )
        return calculate_salary(month.salary, period, flags, advances)

    def attendance(self, staff_id, periods):
        self.get(Staff, staff_id)
        records = self.db.scalars(
            select(Absence).where(Absence.household_id == self.scope, Absence.staff_id == staff_id)
        ).all()
        return {x.day.isoformat(): x.deduct for x in records if x.day.replace(day=1) in periods}

    def attendance_by_staff(self, staff_ids, period):
        """attendance() of many people for one month, in one query."""
        days = {identity: {} for identity in staff_ids}
        for x in self.db.scalars(
            select(Absence).where(
                Absence.household_id == self.scope,
                Absence.staff_id.in_(staff_ids),
                Absence.day >= period,
                Absence.day < shift_month(period, 1),
            )
        ):
            days[x.staff_id][x.day.isoformat()] = x.deduct
        return days

    def set_attendance(self, staff_id, body: AttendanceInput):
        self.lock()
        self.get(Staff, staff_id)
        periods = set(body.visited_periods)
        if any(p.day != 1 for p in periods) or any(
            d.replace(day=1) not in periods for d in [*body.saved, *body.selected]
        ):
            raise HTTPException(422, "Attendance dates must belong to the reviewed calendar months")
        actual = self.attendance(staff_id, periods)
        if actual != {d.isoformat(): flag for d, flag in body.saved.items()}:
            raise HTTPException(409, "Attendance changed. Reload the calendar before confirming.")
        pending = set(body.selected)
        for record in self.db.scalars(
            select(Absence).where(Absence.household_id == self.scope, Absence.staff_id == staff_id)
        ):
            if record.day.replace(day=1) in periods and record.day not in pending:
                self.audit("absence.delete", record, {"day": record.day, "deduct": record.deduct})
                self.db.delete(record)
        for day in pending:
            if day.isoformat() not in actual:
                record = Absence(
                    household_id=self.scope, staff_id=staff_id, day=day, deduct=body.deduct_new
                )
                self.db.add(record)
                self.db.flush()
                self.audit("absence.create", record, after={"day": day, "deduct": body.deduct_new})

    def advances(self, staff_id):
        self.get(Staff, staff_id)
        return [
            serial(
                {
                    "id": x.id,
                    "amount": x.amount,
                    "note": x.note,
                    "date": x.given_on,
                    "version": x.version,
                }
            )
            for x in self.db.scalars(
                select(Advance)
                .where(Advance.household_id == self.scope, Advance.staff_id == staff_id)
                .order_by(Advance.given_on.desc())
            )
        ]

    def save_advance(self, staff_id, amount, note, identifier=None, version=None):
        amount = money(amount)
        self.lock()
        self.get(Staff, staff_id)
        if amount <= ZERO:
            raise HTTPException(422, "Advances must be positive")
        if identifier:
            record = self.get(Advance, identifier, lock=True)
            if record.staff_id != staff_id:
                raise HTTPException(404, "Record not found")
            self.check_version(record, version)
            before = {"amount": record.amount, "note": record.note}
            record.amount, record.note, record.version = amount, note.strip(), record.version + 1
        else:
            record = Advance(
                household_id=self.scope,
                staff_id=staff_id,
                amount=amount,
                note=note.strip(),
                given_on=self.today,
            )
            self.db.add(record)
            before = None
        self.db.flush()
        self.audit("advance.save", record, before, {"amount": amount, "note": note})
        return {"id": str(record.id), "version": record.version}

    def remove_advance(self, identifier, version):
        self.lock()
        record = self.get(Advance, identifier, lock=True)
        self.check_version(record, version)
        self.audit("advance.delete", record, {"amount": record.amount, "given_on": record.given_on})
        self.db.delete(record)

    def obligations(self, paid=False):
        query = select(Obligation).where(
            Obligation.household_id == self.scope, Obligation.removed_at.is_(None)
        )
        if not paid:
            query = query.where(Obligation.paid_at.is_(None))
        return [
            serial(
                {
                    "id": x.id,
                    "label": x.label,
                    "amount": x.amount,
                    "period": x.period,
                    "version": x.version,
                    "paid_at": x.paid_at,
                }
            )
            for x in self.db.scalars(query.order_by(Obligation.period))
        ]

    def pay(self, identifier, version):
        self.lock()
        record = self.get(Obligation, identifier, lock=True)
        if record.removed_at:
            raise HTTPException(404, "Record not found")
        if record.paid_at:
            return {"id": str(record.id), "already_paid": True}
        self.check_version(record, version)
        record.paid_at, record.version = datetime.now(UTC), record.version + 1
        self.db.add(
            Payment(
                household_id=self.scope,
                obligation_id=record.id,
                amount=record.amount,
                paid_at=record.paid_at,
            )
        )
        self.audit(
            "payment.record", record, {"paid": False}, {"paid": True, "amount": record.amount}
        )
        return {"id": str(record.id), "already_paid": False}

    def period_total(self, period):
        return self.period_totals([period])[period]

    def period_totals(self, periods):
        parts = period_parts(self.db, self.scope, periods)
        return {p: (e + h, seen) for p, (e, h, seen) in parts.items()}

    @staticmethod
    def categories(expenses, salary_total):
        categories = {}
        for item in expenses:
            if Decimal(item["amount"]) > 0:
                categories[item["category"]] = categories.get(item["category"], ZERO) + Decimal(
                    item["amount"]
                )
        if salary_total > 0:
            categories["Household Help"] = salary_total
        return chart_slices(categories)

    def report(self, period):
        expenses = self.expenses(period)
        staff = self.staff(period)
        spent = sum((Decimal(x["amount"]) for x in expenses), ZERO)
        salary_total = sum((Decimal(x["salary"]) for x in staff), ZERO)
        return serial(
            {
                "period": period,
                "total": spent + salary_total,
                "categories": self.categories(expenses, salary_total),
                "expenses": expenses,
                "staff": staff,
            }
        )

    def month_summaries(self, periods):
        """The total, categories and expense amounts of report() for many months in two queries."""
        expenses, summaries = {}, {}
        for period, category, subcategory, amount in self.db.execute(
            select(Expense.period, Category.name, Subcategory.name, Expense.amount)
            .join(Subcategory, Expense.subcategory_id == Subcategory.id)
            .join(Category, Subcategory.category_id == Category.id)
            .where(Expense.household_id == self.scope, Expense.period.in_(periods))
            .order_by(Category.name, Subcategory.name)
        ):
            expenses.setdefault(period, []).append(
                {"category": category, "subcategory": subcategory, "amount": amount}
            )
        salaries = {
            period: amount
            for period, amount in self.db.execute(
                select(StaffMonth.period, func.sum(StaffMonth.salary))
                .where(
                    StaffMonth.household_id == self.scope,
                    StaffMonth.period.in_(periods),
                    StaffMonth.active.is_(True),
                )
                .group_by(StaffMonth.period)
            )
        }
        for period in periods:
            items, salary_total = expenses.get(period, []), salaries.get(period, ZERO)
            categories = {}
            for item in items:
                if item["amount"] > 0:
                    categories[item["category"]] = (
                        categories.get(item["category"], ZERO) + item["amount"]
                    )
            if salary_total > 0:
                categories["Household Help"] = salary_total
            summaries[period] = serial(
                {
                    "total": sum((x["amount"] for x in items), ZERO) + salary_total,
                    "categories": chart_slices(categories),
                    "expenses": items,
                }
            )
        return summaries

    def dashboard(self):
        periods = [shift_month(self.period, offset) for offset in range(-5, 1)]
        self.lock()  # Before the first read: writers wait, so the figures below agree.
        parts = period_parts(self.db, self.scope, periods)
        staff = self.staff(self.period)
        self.update_alerts(parts, staff)
        totals = {p: (e + h, seen) for p, (e, h, seen) in parts.items()}
        unpaid = self.db.execute(
            select(Obligation.period, func.sum(Obligation.amount))
            .where(
                Obligation.household_id == self.scope,
                Obligation.paid_at.is_(None),
                Obligation.removed_at.is_(None),
            )
            .group_by(Obligation.period)
        ).all()
        salary_total = sum((Decimal(x["salary"]) for x in staff), ZERO)
        return serial(
            {
                "period": self.period,
                "total": totals[self.period][0],
                "average": monthly_average([totals[p] for p in periods[-3:]]),
                "aging": aging([(p, amount) for p, amount in unpaid], self.today),
                "trend": [{"period": p, "amount": totals[p][0]} for p in periods],
                "breakdown": self.categories(self.expenses(self.period), salary_total),
                "staff": staff,
                "alerts": [
                    {"id": str(x.id), "text": x.text}
                    for x in self.db.scalars(
                        select(Alert).where(
                            Alert.household_id == self.scope, Alert.dismissed.is_(False)
                        )
                    )
                ],
            }
        )

    def refresh_alerts(self):
        self.lock()
        months = [self.period, shift_month(self.period, -1)]
        self.update_alerts(period_parts(self.db, self.scope, months), self.staff(self.period))

    def update_alerts(self, parts, active):
        """The caller holds the household lock and read both arguments under it."""
        months = [self.period, shift_month(self.period, -1)]
        current, previous = (
            parts[month][0] + salaries
            for month, salaries in zip(
                months, carried_salaries(self.db, self.scope, months), strict=True
            )
        )
        # Each text names its month, so dismissing one never hides a later month's alert.
        label = f"{self.period:%B %Y}"
        notices = []
        if spending_increased(current, previous):
            notices.append(
                (f"Your expenses in {label} are over 15% higher than the month before.", None)
            )
        names = {x["name"] for x in active}
        for person in active:
            if person["calculation"]["absences"] > 2:
                notices.append(
                    (
                        f"{person['name']} has been absent more than 2 days in {label}.",
                        person["name"],
                    )
                )
        existing = self.db.scalars(select(Alert).where(Alert.household_id == self.scope)).all()
        current_texts = {text for text, _ in notices}
        for alert in existing:
            departed = alert.staff_name and alert.staff_name not in names
            resolved = not alert.dismissed and alert.text not in current_texts
            if departed or resolved:
                self.db.delete(alert)
        texts = {x.text for x in existing}
        for text, name in notices:
            if text not in texts:
                self.db.add(
                    Alert(household_id=self.scope, text=text, staff_name=name, dismissed=False)
                )
                texts.add(text)
        self.db.flush()


def shift_month(value: date, offset: int) -> date:
    absolute = value.year * 12 + value.month - 1 + offset
    return date(absolute // 12, absolute % 12 + 1, 1)


def chart_slices(grouped):
    from decimal import ROUND_HALF_UP

    positive = {name: amount for name, amount in grouped.items() if amount > 0}
    total = sum(positive.values(), ZERO)
    return (
        [
            {
                "name": name,
                "amount": amount,
                "share": (amount * 100 / total).quantize(Decimal("0.1"), ROUND_HALF_UP),
            }
            for name, amount in positive.items()
        ]
        if total
        else []
    )
