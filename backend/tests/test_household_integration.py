from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.models.tables import AuditEvent, Expense, Obligation, Payment
from app.services.household import shift_month

pytestmark = pytest.mark.integration
ORIGIN = {"origin": "http://localhost:3000"}


def account(client, email="finance@example.com"):
    response = client.post(
        "/api/auth/signup",
        headers=ORIGIN,
        json={"email": email, "password": "financial-test-password"},
    )
    assert response.status_code == 201, response.text
    return {**ORIGIN, "x-csrf-token": response.json()["csrf"]}


def subcategory(client, category, name):
    catalog = client.get("/api/catalog").json()
    return next(
        s["id"]
        for c in catalog
        if c["name"] == category
        for s in c["subcategories"]
        if s["name"] == name
    )


def test_expense_replacement_original_obligation_and_idempotent_payment(postgres):
    with TestClient(app) as client:
        headers = account(client)
        sub = subcategory(client, "Utilities", "Electricity")
        assert (
            client.put(
                f"/api/expenses/{sub}", headers=headers, json={"amount": "1200.00"}
            ).status_code
            == 200
        )
        old = client.get("/api/expenses").json()[0]
        assert (
            client.put(
                f"/api/expenses/{sub}",
                headers=headers,
                json={"amount": "2500.00", "version": old["version"]},
            ).status_code
            == 200
        )
        assert (
            client.put(
                f"/api/expenses/{sub}",
                headers=headers,
                json={"amount": "3000.00", "version": old["version"]},
            ).status_code
            == 409
        )
        obligation = client.get("/api/obligations").json()[0]
        assert obligation["amount"] == "1200.00"
        for _ in range(2):
            result = client.post(
                f"/api/obligations/{obligation['id']}/pay",
                headers=headers,
                json={"version": obligation["version"]},
            )
            assert result.status_code == 200
        assert client.get("/api/obligations").json() == []
        assert client.get("/api/dashboard").json()["total"] == "2500.00"
        with postgres() as db:
            assert db.scalar(select(func.count()).select_from(Payment)) == 1
            assert db.scalar(select(func.count()).select_from(AuditEvent)) == 3


def test_staff_duplicate_attendance_snapshot_all_time_advances_and_history(postgres):
    with TestClient(app) as client:
        headers = account(client)
        role = subcategory(client, "Household Help", "Cook")
        result = client.post(
            "/api/staff", headers=headers, json={"name": "Meera", "role_id": role, "salary": "9000"}
        )
        assert result.status_code == 201, result.text
        identity = result.json()["identity"]
        assert (
            client.post(
                "/api/staff",
                headers=headers,
                json={"name": " meera ", "role_id": role, "salary": "9000"},
            ).status_code
            == 409
        )
        current = date.fromisoformat(client.get("/api/dashboard").json()["period"])
        day = current.replace(day=1).isoformat()
        body = {
            "saved": {},
            "selected": [day],
            "visited_periods": [current.isoformat()],
            "deduct_new": True,
        }
        assert (
            client.put(f"/api/staff/{identity}/attendance", headers=headers, json=body).status_code
            == 200
        )
        assert (
            client.put(f"/api/staff/{identity}/attendance", headers=headers, json=body).status_code
            == 409
        )
        body["saved"] = {day: True}
        body["deduct_new"] = False
        assert (
            client.put(f"/api/staff/{identity}/attendance", headers=headers, json=body).status_code
            == 200
        )
        assert client.get(f"/api/staff/{identity}/attendance").json()[day] is True
        assert (
            client.post(
                f"/api/staff/{identity}/advances",
                headers=headers,
                json={"amount": "1000", "note": "Travel"},
            ).status_code
            == 201
        )
        advance = client.get(f"/api/staff/{identity}/advances").json()[0]
        assert (
            client.put(
                f"/api/advances/{advance['id']}",
                headers=headers,
                json={"amount": "1200", "note": "Updated", "version": advance["version"]},
            ).status_code
            == 200
        )
        assert client.get(f"/api/staff/{identity}/advances").json()[0]["date"] == advance["date"]
        person = client.get("/api/staff").json()[0]
        assert person["calculation"]["deductible_absences"] == 1
        assert person["calculation"]["advances"] == "1200.00"
        assert (
            client.delete(
                f"/api/staff-months/{person['id']}?version={person['version']}&confirm_scope=true",
                headers=headers,
            ).status_code
            == 200
        )
        assert client.get("/api/staff").json() == []
        assert client.get(f"/api/staff/{identity}/history").json()[0]["active"] is False
        assert client.get("/api/obligations").json() == []


def test_user_isolation_and_database_composite_foreign_key(postgres):
    with TestClient(app) as a, TestClient(app) as b:
        ha = account(a, "one@example.com")
        hb = account(b, "two@example.com")
        sub = subcategory(a, "Utilities", "Water")
        result = a.put(f"/api/expenses/{sub}", headers=ha, json={"amount": "650"})
        identifier = result.json()["id"]
        assert b.get("/api/expenses").json() == []
        assert b.put(f"/api/expenses/{sub}", headers=hb, json={"amount": "5"}).status_code == 404
        assert (
            b.delete(
                f"/api/expenses/{identifier}?version=1&confirm_scope=true", headers=hb
            ).status_code
            == 404
        )
        other_household = UUID(b.get("/api/auth/session").json()["household"]["id"])
        with postgres() as db:
            db.add(
                Expense(
                    household_id=other_household,
                    subcategory_id=UUID(sub),
                    period=date(2026, 11, 1),
                    amount=Decimal("1"),
                    recorded_on=date(2026, 11, 1),
                )
            )
            with pytest.raises(IntegrityError):
                db.flush()
            db.rollback()


def test_utility_removal_preserves_paid_and_removes_unpaid_across_periods(postgres):
    with TestClient(app) as client:
        headers = account(client)
        sub = subcategory(client, "Utilities", "Water")
        client.put(f"/api/expenses/{sub}", headers=headers, json={"amount": "650"})
        record = client.get("/api/expenses").json()[0]
        household = UUID(client.get("/api/auth/session").json()["household"]["id"])
        current = date.fromisoformat(client.get("/api/dashboard").json()["period"])
        from datetime import UTC, datetime

        with postgres() as db:
            db.add(
                Obligation(
                    household_id=household,
                    subcategory_id=UUID(sub),
                    period=shift_month(current, -1),
                    label="Water",
                    amount=Decimal("100"),
                )
            )
            db.add(
                Obligation(
                    household_id=household,
                    subcategory_id=UUID(sub),
                    period=shift_month(current, -2),
                    label="Water",
                    amount=Decimal("200"),
                    paid_at=datetime.now(UTC),
                )
            )
            db.commit()
        assert (
            client.delete(
                f"/api/expenses/{record['id']}?version=1&confirm_scope=true", headers=headers
            ).status_code
            == 200
        )
        remaining = client.get("/api/obligations?include_paid=true").json()
        assert len(remaining) == 1 and remaining[0]["amount"] == "200.00"
        with postgres() as db:
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(Obligation)
                    .where(Obligation.removed_at.is_not(None))
                )
                == 2
            )
