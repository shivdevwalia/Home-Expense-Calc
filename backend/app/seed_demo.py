"""Opt-in synthetic household stored through the real domain services; never overwrite accounts."""

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.config import settings
from app.core.db import session_factory
from app.core.security import passwords
from app.models.tables import Household, User
from app.schemas.household import AttendanceInput
from app.services.catalog import seed_catalog
from app.services.finance import money
from app.services.household import HouseholdService, shift_month

EMAIL, PASSWORD = "demo@home-expense.local", "HomeDemo!2026"


def seed(db, today):
    if db.scalar(select(User).where(User.email == EMAIL)):
        return False
    user = User(email=EMAIL, password_hash=passwords.hash(PASSWORD))
    db.add(user)
    db.flush()
    household = Household(owner_id=user.id, timezone=settings().household_timezone)
    db.add(household)
    db.flush()
    seed_catalog(db, household.id)
    db.flush()
    current = today.replace(day=1)
    catalog = HouseholdService(db, user, household).catalog()
    subs = {(c["name"], s["name"]): s["id"] for c in catalog for s in c["subcategories"]}
    from uuid import UUID

    people = [
        ("Sunita Sharma", "Housekeeper", 9000),
        ("Kavita Patel", "Housekeeper", 6500),
        ("Meera Singh", "Cook", 8500),
        ("Rahul Verma", "Driver", 12000),
    ]
    identities = {}
    for back in range(17, -1, -1):
        period = shift_month(current, -back)
        service = HouseholdService(db, user, household, as_of=period)
        variation = ((17 - back) % 5) * 180
        rows = [
            ("Home & Living", "Rent", 24000),
            ("Home & Living", "Maintenance", 10500 if back == 0 else 1500),
            ("Home & Living", "Shopping", 4200 if back % 4 == 0 else 900),
            ("Food & Groceries", "Groceries", 11000 if back == 0 else 6200 + variation),
            ("Food & Groceries", "Dining Out", 4800 if back == 0 else 1200 + variation),
            ("Transport", "Fuel", 2800 + variation),
            ("Transport", "Public Transport", 0 if back == 0 else 450),
            ("Utilities", "Electricity", 1950 + variation),
            ("Utilities", "Internet", 999),
            ("Utilities", "Water", 650),
            ("Utilities", "Gas", 1150),
        ]
        for category, sub, amount in rows:
            service.set_expense(UUID(subs[(category, sub)]), money(amount))
        for index, (name, role, salary) in enumerate(people):
            if name == "Kavita Patel" and back > 8:
                continue
            result = service.add_staff(
                name, UUID(subs[("Household Help", role)]), money(salary - (500 if back > 5 else 0))
            )
            identity = UUID(result["identity"])
            identities[name] = identity
            days = (
                ([1, 3, 5] if index == 0 else [2] if index == 1 else [1, 4] if index == 2 else [])
                if back == 0
                else [2 + i * 5 for i in range((back + index) % 4)]
            )
            # Preserve mixed deduction flags using separate confirmation batches.
            saved = {}
            for i, day in enumerate(days):
                chosen = period.replace(day=day)
                service.set_attendance(
                    identity,
                    AttendanceInput(
                        saved=saved,
                        selected=[*saved, chosen],
                        visited_periods=[period],
                        deduct_new=i != 1,
                    ),
                )
                saved = service.attendance(identity, {period})
        for bill in service.obligations():
            if bill["period"] != period.isoformat():
                continue
            leave = (
                back == 0
                or (back == 1 and bill["label"] in {"Electricity", "Cook - Meera Singh"})
                or (back == 2 and bill["label"] == "Gas")
                or (back == 3 and bill["label"] == "Water")
            )
            if not leave:
                service.pay(UUID(bill["id"]), bill["version"])
    previous = HouseholdService(db, user, household, as_of=shift_month(current, -1).replace(day=15))
    previous.save_advance(
        identities["Sunita Sharma"], money(1000), "School supplies — previous month"
    )
    previous.save_advance(
        identities["Rahul Verma"], money(13000), "Emergency advance — demonstrates zero minimum"
    )
    service = HouseholdService(db, user, household, as_of=today)
    service.save_advance(identities["Sunita Sharma"], money(500), "Travel")
    service.save_advance(identities["Meera Singh"], money(1200), "Family expenses")
    service.refresh_alerts()
    return True


if __name__ == "__main__":
    today = datetime.now(ZoneInfo(settings().household_timezone)).date()
    with session_factory()() as db, db.begin():
        created = seed(db, today)
    if created:
        print(f"Synthetic demo created: {EMAIL} / {PASSWORD}. Existing accounts unchanged.")
    else:
        print("Demo account already exists; its password and records were left unchanged.")
