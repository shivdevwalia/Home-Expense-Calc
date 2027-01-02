"""The set-based reads must give the figures of the one-person, one-month rules they replace."""

from calendar import monthrange
from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.api.household import attendance_trend, category_details
from app.main import app
from app.models.tables import (
    Absence,
    Advance,
    Alert,
    Category,
    Expense,
    Household,
    Obligation,
    Staff,
    StaffMonth,
    Subcategory,
    User,
)
from app.services.household import HouseholdService, serial

pytestmark = pytest.mark.integration

TODAY = date(2024, 3, 20)
MARCH, FEBRUARY, JANUARY, OCTOBER = (
    date(2024, 3, 1),
    date(2024, 2, 1),
    date(2024, 1, 1),
    date(2023, 10, 1),
)
HIGHER = "Your expenses in March 2024 are over 15% higher than the month before."


def signup(factory, email):
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/signup",
            headers={"origin": "http://localhost:3000"},
            json={"email": email, "password": "reads-test-password"},
        )
        assert response.status_code == 201
    db = factory()
    user = db.get(User, UUID(response.json()["user"]["id"]))
    house = db.scalar(select(Household).where(Household.owner_id == user.id))
    return HouseholdService(db, user, house, as_of=TODAY)


def add(service, model, **values):
    record = model(id=uuid4(), household_id=service.scope, **values)
    service.db.add(record)
    service.db.flush()
    return record.id


def subcategory(service, category, name):
    parent = service.db.scalar(
        select(Category.id).where(Category.household_id == service.scope, Category.name == category)
    )
    return service.db.scalar(
        select(Subcategory.id).where(Subcategory.category_id == parent, Subcategory.name == name)
    ) or add(service, Subcategory, category_id=parent, name=name)


def spend(service, period, name, amount):
    add(
        service,
        Expense,
        subcategory_id=subcategory(service, "Utilities", name),
        period=period,
        amount=Decimal(amount),
        recorded_on=period,
    )


def person(service, name, role="Cook"):
    role_id = subcategory(service, "Household Help", role)
    return add(service, Staff, role_id=role_id, name=name, normalized_name=name.casefold())


def month(service, staff, period, salary, active=True, ended_on=None):
    return add(
        service,
        StaffMonth,
        staff_id=staff,
        period=period,
        salary=Decimal(salary),
        active=active,
        employed_from=period,
        ended_on=ended_on,
    )


def absent(service, staff, *days, deduct=True):
    for day in days:
        add(service, Absence, staff_id=staff, day=day, deduct=deduct)


def advance(service, staff, amount, day):
    add(service, Advance, staff_id=staff, amount=Decimal(amount), given_on=day)


@pytest.fixture
def household(postgres):
    service = signup(postgres, "reads@example.com")
    yield service
    service.db.close()


@pytest.fixture
def staffed(household):
    s = household
    anna, bela, chad, dina = (person(s, n) for n in ("Anna", "Bela", "Chad", "Dina"))
    for staff, salary in ((anna, "1000.01"), (bela, "500.00"), (chad, "0"), (dina, "777.77")):
        month(s, staff, MARCH, salary)
    # Month edges, a day that is not deducted, and other months that must not count.
    absent(s, anna, MARCH, date(2024, 3, 31), date(2024, 2, 29), date(2024, 4, 1))
    absent(s, anna, date(2024, 3, 10), deduct=False)
    advance(s, anna, "10.10", JANUARY)
    advance(s, anna, "20.25", MARCH)
    advance(s, bela, "9999.00", FEBRUARY)  # More than the salary: nothing remains.
    s.db.commit()
    return s


def statements(service, action):
    seen = []

    def record(conn, cursor, statement, parameters, context, many):
        seen.append(statement)

    engine = service.db.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        action()
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return seen


def test_staff_list_matches_the_single_person_calculation(staffed):
    rows = staffed.staff(MARCH)
    assert [x["name"] for x in rows] == ["Anna", "Bela", "Chad", "Dina"]
    for row in rows:
        single = staffed.salary(UUID(row["identity"]), MARCH)
        assert row["calculation"] == serial(asdict(single))
    anna, bela = rows[0]["calculation"], rows[1]["calculation"]
    assert (anna["absences"], anna["deductible_absences"], anna["advances"]) == (3, 2, "30.35")
    assert anna["remaining"] == "905"  # 1000.01 - 2/31 of it - 30.35
    assert bela["remaining"] == "0.00"
    assert staffed.staff(JANUARY) == []


def test_reads_never_include_another_household(staffed, postgres):
    before = staffed.dashboard(), staffed.report(MARCH)
    other = signup(postgres, "reads-other@example.com")
    try:
        staff = person(other, "Anna")
        month(other, staff, MARCH, "4000")
        absent(other, staff, *(MARCH + timedelta(days=i) for i in range(5)))
        advance(other, staff, "100", MARCH)
        spend(other, MARCH, "Gas", "123.45")
        other.db.commit()
        assert (staffed.dashboard(), staffed.report(MARCH)) == before
        assert other.dashboard()["total"] == "4123.45"
    finally:
        other.db.close()


def test_dashboard_figures(household):
    s = household
    staff = person(s, "Anna")
    month(s, staff, MARCH, "100.00")
    month(s, staff, FEBRUARY, "100.00")
    month(s, person(s, "Gone"), MARCH, "900.00", active=False)
    spend(s, MARCH, "Gas", "50.55")
    spend(s, MARCH, "Water", "0")
    spend(s, OCTOBER, "Gas", "7.00")
    gas = subcategory(s, "Utilities", "Gas")
    for period, amount in ((MARCH, "50.55"), (FEBRUARY, "1.10"), (FEBRUARY, "2.20")):
        add(s, Obligation, subcategory_id=gas, label="Bill", period=period, amount=Decimal(amount))
        gas = subcategory(s, "Utilities", f"Extra {amount}")
    result = s.dashboard()
    assert result["total"] == "150.55"
    assert result["average"] == "125"  # January has no records, so it is not averaged.
    assert [x["amount"] for x in result["trend"]] == [
        "7.00",
        "0.00",
        "0.00",
        "0.00",
        "100.00",
        "150.55",
    ]
    assert result["aging"] == {"total": "53.85", "recent": "50.55", "older": "3.30"}
    assert result["breakdown"] == s.report(MARCH)["categories"]
    assert [(x["name"], x["amount"]) for x in result["breakdown"]] == [
        ("Utilities", "50.55"),
        ("Household Help", "100.00"),
    ]
    assert result["staff"] == s.staff(MARCH)
    assert s.period_total(JANUARY) == (Decimal("0.00"), False)


def test_spending_alert_carries_salaries_forward(household):
    s = household
    # No March row: Anna still counts in both months, so spending did not rise.
    month(s, person(s, "Anna"), JANUARY, "1000")
    spend(s, FEBRUARY, "Gas", "100")
    spend(s, MARCH, "Gas", "200")
    assert s.dashboard()["alerts"] == []
    # Ended before the end of February: she counts in neither month.
    record = s.db.scalar(select(StaffMonth).where(StaffMonth.household_id == s.scope))
    record.ended_on = date(2024, 2, 28)
    assert [x["text"] for x in s.dashboard()["alerts"]] == [HIGHER]


def test_absence_alerts_are_created_once_and_dropped_with_the_person(household):
    s = household
    staff = person(s, "Anna")
    row = month(s, staff, MARCH, "100")
    absent(s, staff, *(MARCH + timedelta(days=i) for i in range(3)), deduct=False)
    text = "Anna has been absent more than 2 days in March 2024."
    for _ in range(2):
        assert text in [x["text"] for x in s.dashboard()["alerts"]]
    s.db.scalar(select(Alert).where(Alert.text == text)).dismissed = True
    assert text not in [x["text"] for x in s.dashboard()["alerts"]]
    s.db.get(StaffMonth, row).active = False
    s.dashboard()
    assert s.db.scalar(select(Alert).where(Alert.text == text)) is None


def test_dismissed_alert_returns_for_a_later_month(household):
    s = household
    spend(s, FEBRUARY, "Gas", "100")
    spend(s, MARCH, "Gas", "200")
    assert [x["text"] for x in s.dashboard()["alerts"]] == [HIGHER]
    s.db.scalar(select(Alert)).dismissed = True
    assert s.dashboard()["alerts"] == []
    s.period = date(2024, 4, 1)
    spend(s, s.period, "Gas", "400")
    assert [x["text"] for x in s.dashboard()["alerts"]] == [
        "Your expenses in April 2024 are over 15% higher than the month before."
    ]


def test_alert_disappears_once_it_is_no_longer_true(household):
    s = household
    spend(s, FEBRUARY, "Gas", "100")
    spend(s, MARCH, "Gas", "200")
    assert [x["text"] for x in s.dashboard()["alerts"]] == [HIGHER]
    spend(s, FEBRUARY, "Water", "500")
    assert s.dashboard()["alerts"] == []


def test_returning_staff_are_matched_whatever_the_letter_case(household):
    s = household
    meera = person(s, "Meera")
    month(s, meera, FEBRUARY, "9000")
    role = s.db.get(Staff, meera).role_id
    result = s.add_staff(" meera ", role, "9500")
    assert result["identity"] == str(meera)
    assert [x["name"] for x in s.staff(MARCH)] == ["Meera"]
    assert s.obligations()[-1]["label"].endswith(" - Meera")


def test_returning_staff_prefer_the_exact_spelling_among_old_duplicates(household):
    s = household
    first, second = person(s, "Meera"), person(s, "meera")
    role = s.db.get(Staff, first).role_id
    assert s.add_staff("meera", role, "9500")["identity"] == str(second)


def test_dashboard_locks_the_household_before_reading_it(staffed):
    seen = statements(staffed, staffed.dashboard)
    assert "FOR UPDATE" in seen[0]


def test_details_and_trend(household):
    s = household
    anna, bela, driver = person(s, "Anna"), person(s, "Bela"), person(s, "Dan", "Driver")
    end = MARCH.replace(day=monthrange(2024, 3)[1])
    month(s, anna, MARCH, "100", ended_on=end)
    month(s, bela, MARCH, "40", ended_on=end - timedelta(days=1))
    month(s, driver, MARCH, "60.50")
    absent(s, anna, MARCH, date(2024, 2, 29), end)
    absent(s, driver, MARCH)
    # Bela left before the last day: in the report total, but not in the role details.
    details = category_details("Household Help", "2024-03", s)
    assert {x["name"]: x["amount"] for x in details["items"]} == {
        "Cook": "100.00",
        "Driver": "60.50",
    }
    assert s.report(MARCH)["total"] == "200.50"
    trend = attendance_trend("Cook", s)
    assert trend["people"] == ["Anna", "Bela"]
    assert trend["months"][-2:] == [
        {"period": "2024-02-01", "Anna": 1, "Bela": 0},
        {"period": "2024-03-01", "Anna": 2, "Bela": 0},
    ]
    assert attendance_trend("Nobody", s)["people"] == []


def test_query_counts_do_not_grow_with_staff(staffed):
    s = staffed
    reads = (
        s.dashboard,
        s.catalog,
        lambda: s.staff(MARCH),
        lambda: s.report(MARCH),
        lambda: attendance_trend("Cook", s),
        lambda: category_details("Household Help", "2024-03", s),
    )
    for read in reads:
        read()
    before = [len(statements(s, read)) for read in reads]
    for i in range(10):
        month(s, person(s, f"Extra {i}"), MARCH, "10")
    s.db.commit()
    assert s.household.id  # Reload what the commit expired before counting.
    assert [len(statements(s, read)) for read in reads] == before
    assert before[0] <= 9
