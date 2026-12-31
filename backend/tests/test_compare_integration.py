"""The assistant's month comparison must match report() while reading months in one go."""

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.agents.graph import ReadQuery, run_read
from app.main import app
from app.models.tables import Category, Expense, Household, Staff, StaffMonth, Subcategory, User
from app.services.household import HouseholdService

pytestmark = pytest.mark.integration

FULL, ZEROS, SALARY, INACTIVE, EMPTY, LATER = (date(2024, m, 1) for m in range(1, 7))


def signup(factory, email):
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/signup",
            headers={"origin": "http://localhost:3000"},
            json={"email": email, "password": "compare-test-password"},
        )
        assert response.status_code == 201
    db = factory()
    user = db.get(User, UUID(response.json()["user"]["id"]))
    house = db.scalar(select(Household).where(Household.owner_id == user.id))
    return db, HouseholdService(db, user, house)


def add(service, model, **values):
    record = model(id=uuid4(), household_id=service.scope, **values)
    service.db.add(record)
    service.db.flush()
    return record.id


def subcategory(service, category, name):
    parent = service.db.scalar(
        select(Category.id).where(Category.household_id == service.scope, Category.name == category)
    ) or add(service, Category, name=category)
    return service.db.scalar(
        select(Subcategory.id).where(
            Subcategory.household_id == service.scope,
            Subcategory.category_id == parent,
            Subcategory.name == name,
        )
    ) or add(service, Subcategory, category_id=parent, name=name)


def spend(service, period, category, name, amount):
    add(
        service,
        Expense,
        subcategory_id=subcategory(service, category, name),
        period=period,
        amount=Decimal(amount),
        recorded_on=period,
    )


def employ(service, period, salary, active=True):
    role = subcategory(service, "Household Help", "Cook")
    name = f"Person {uuid4().hex}"
    staff = add(service, Staff, role_id=role, name=name, normalized_name=name.casefold())
    add(
        service,
        StaffMonth,
        staff_id=staff,
        period=period,
        salary=Decimal(salary),
        active=active,
        employed_from=period,
    )


@pytest.fixture
def household(postgres):
    db, service = signup(postgres, "compare@example.com")
    # "Pets" is a category and also a subcategory of another category.
    spend(service, FULL, "Pets", "Vet", "10.10")
    spend(service, FULL, "Pets", "Pet food", "20.20")
    spend(service, FULL, "Leisure", "Pets", "5.05")
    spend(service, FULL, "Leisure", "Cinema", "0")
    employ(service, FULL, "100.00")
    employ(service, FULL, "50.50")
    employ(service, FULL, "999.00", active=False)
    spend(service, ZEROS, "Pets", "Vet", "0")
    employ(service, SALARY, "70.00")
    employ(service, INACTIVE, "80.00", active=False)
    spend(service, LATER, "Leisure", "Pets", "7.00")
    db.commit()
    yield service
    db.close()


def compare(service, periods, category=""):
    months = [p.isoformat()[:7] for p in periods]
    return run_read(service, ReadQuery(operation="compare", periods=months, category=category))


def test_compare_matches_the_monthly_report_in_requested_order(household):
    periods = [LATER, FULL, ZEROS, SALARY, INACTIVE, EMPTY, FULL]
    result = compare(household, periods)
    reports = [household.report(p) for p in periods]
    assert result["periods"] == [
        {"period": r["period"], "amount": r["total"], "categories": r["categories"]}
        for r in reports
    ]
    assert [x["amount"] for x in result["periods"]] == [
        "7.00",
        "185.85",
        "0.00",
        "70.00",
        "0.00",
        "0.00",
        "185.85",
    ]
    # Alphabetical, salaries last, zero amounts left out, shares rounded half up.
    assert result["periods"][1]["categories"] == [
        {"name": "Leisure", "amount": "5.05", "share": "2.7"},
        {"name": "Pets", "amount": "30.30", "share": "16.3"},
        {"name": "Household Help", "amount": "150.50", "share": "81.0"},
    ]
    assert result["last_minus_first"] == "178.85"
    assert result["total_over_selected_periods"] == "448.70"
    assert result["highest"] == result["periods"][1]
    assert [(x["category"], x["change"]) for x in result["category_changes"]] == [
        ("Household Help", "150.50"),
        ("Pets", "30.30"),
        ("Leisure", "-1.95"),
    ]


@pytest.mark.parametrize(
    "category, amounts",
    [
        ("leisure", ["5.05", "0.00", "7.00"]),
        ("PET FOOD", ["20.20", "0.00", "0.00"]),
        ("household help", ["150.50", "70.00", "0.00"]),
        # The category wins; a month without it falls back to the subcategory.
        ("Pets", ["30.30", "0.00", "7.00"]),
        ("Unknown", ["0.00", "0.00", "0.00"]),
    ],
)
def test_compare_filters_by_category_then_subcategory(household, category, amounts):
    result = compare(household, [FULL, SALARY, LATER], category)
    assert [x["amount"] for x in result["periods"]] == amounts
    assert all(x["categories"] == [] for x in result["periods"])
    assert result["category"] == category
    assert result["category_changes"] == []


def test_compare_rejects_an_invalid_month(household):
    with pytest.raises(HTTPException) as error:
        run_read(household, ReadQuery(operation="compare", periods=["2024-01", "January"]))
    assert error.value.status_code == 422


def test_compare_never_includes_another_household(household, postgres):
    before = [compare(household, [FULL, EMPTY]), compare(household, [FULL, EMPTY], "Pets")]
    db, other = signup(postgres, "compare-other@example.com")
    try:
        for period in (FULL, EMPTY):
            spend(other, period, "Pets", "Vet", "4000")
            employ(other, period, "5000")
        db.commit()
        household.db.rollback()
        assert before == [
            compare(household, [FULL, EMPTY]),
            compare(household, [FULL, EMPTY], "Pets"),
        ]
        assert compare(other, [EMPTY])["periods"][0]["amount"] == "9000.00"
    finally:
        db.close()


def test_compare_query_count_does_not_grow_with_months_or_staff(household):
    def queries(periods, category=""):
        statements = []

        def record(*args):
            statements.append(args[2])

        engine = household.db.get_bind()
        event.listen(engine, "before_cursor_execute", record)
        try:
            compare(household, periods, category)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    year = [date(2024, m, 1) for m in range(1, 13)]
    assert household.scope  # Load the household row before counting.
    assert queries([FULL]) == queries(year) == queries(year, "Pets") == 2
    for period in year:
        for _ in range(5):
            employ(household, period, "10.00")
    assert queries(year) == queries(year, "Pets") == 2
