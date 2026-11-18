from datetime import date
from io import BytesIO
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.main import app
from app.models.tables import Alert, Household, StaffMonth, User
from app.services.household import shift_month

pytestmark = pytest.mark.integration


def account(client):
    result = client.post(
        "/api/auth/signup",
        headers={"origin": "http://localhost:3000"},
        json={"email": "profile@example.com", "password": "profile-test-password"},
    )
    assert result.status_code == 201
    return {"origin": "http://localhost:3000", "x-csrf-token": result.json()["csrf"]}


def test_avatar_is_validated_reencoded_scoped_and_removable(postgres):
    with TestClient(app) as client:
        headers = account(client)
        assert client.get("/api/profile/avatar").status_code == 404
        assert (
            client.put(
                "/api/profile/avatar",
                headers=headers,
                files={"file": ("fake.png", b"not-an-image", "image/png")},
            ).status_code
            == 422
        )
        image = Image.new("RGB", (20, 20), (120, 150, 90))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        assert (
            client.put(
                "/api/profile/avatar",
                headers=headers,
                files={"file": ("avatar.png", buffer.getvalue(), "image/png")},
            ).status_code
            == 200
        )
        result = client.get("/api/profile/avatar")
        assert result.headers["content-type"] == "image/webp"
        assert Image.open(BytesIO(result.content)).size == (20, 20)
        assert client.delete("/api/profile/avatar", headers=headers).status_code == 200
        assert client.get("/api/profile/avatar").status_code == 404


def test_alert_effective_salary_not_future_salary_and_dismissal_persists(postgres):
    with TestClient(app) as client:
        headers = account(client)
        role = next(
            s["id"]
            for c in client.get("/api/catalog").json()
            if c["name"] == "Household Help"
            for s in c["subcategories"]
            if s["name"] == "Cook"
        )
        client.post(
            "/api/staff",
            headers=headers,
            json={"name": "Sunita", "role_id": role, "salary": "20000"},
        )
        person = client.get("/api/staff").json()[0]
        current = date.fromisoformat(person["period"])
        previous = shift_month(current, -1)
        with postgres() as db:
            month = db.get(StaffMonth, UUID(person["id"]))
            month.employed_from = previous
            db.add(
                StaffMonth(
                    household_id=month.household_id,
                    staff_id=month.staff_id,
                    period=previous,
                    salary=10000,
                    active=True,
                    employed_from=previous,
                )
            )
            db.commit()
        dashboard = client.get("/api/dashboard").json()
        alert = next(x for x in dashboard["alerts"] if "15%" in x["text"])
        assert client.post(f"/api/alerts/{alert['id']}/dismiss", headers=headers).status_code == 200
        assert not client.get("/api/dashboard").json()["alerts"]
        with postgres() as db:
            assert len(db.scalars(select(Alert)).all()) == 1


def test_agent_history_isolation_and_secrets_not_in_responses(postgres):
    with TestClient(app) as client, TestClient(app) as other:
        headers = account(client)
        conversation = client.post("/api/ai/conversations", headers=headers).json()["id"]
        second = other.post(
            "/api/auth/signup",
            headers={"origin": "http://localhost:3000"},
            json={"email": "other@example.com", "password": "other-test-password"},
        )
        assert second.status_code == 201
        assert other.get(f"/api/ai/conversations/{conversation}").status_code == 404
        assert other.get("/api/ai/conversations").json() == []
        response = client.get("/api/ai/status")
        assert set(response.json()) == {"configured", "model"}
        assert client.get("/.env").status_code == 404
        assert client.get("/api/local-mail").status_code == 404
        with postgres() as db:
            assert len(db.scalars(select(User)).all()) == 2
            assert len(db.scalars(select(Household)).all()) == 2
