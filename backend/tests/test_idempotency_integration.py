from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models.tables import Advance

pytestmark = pytest.mark.integration


def test_financial_request_retry_reuses_receipt_but_rejects_changed_payload(postgres):
    with TestClient(app) as client:
        session = client.post(
            "/api/auth/signup",
            headers={"origin": "http://localhost:3000"},
            json={"email": "retry@example.com", "password": "retry-test-password"},
        ).json()
        headers = {"origin": "http://localhost:3000", "x-csrf-token": session["csrf"]}
        role = next(
            s["id"]
            for c in client.get("/api/catalog").json()
            if c["name"] == "Household Help"
            for s in c["subcategories"]
            if s["name"] == "Cook"
        )
        identity = client.post(
            "/api/staff", headers=headers, json={"name": "Meera", "role_id": role, "salary": "9000"}
        ).json()["identity"]
        key = str(uuid4())
        headers["idempotency-key"] = key
        first = client.post(
            f"/api/staff/{identity}/advances",
            headers=headers,
            json={"amount": "500", "note": "Travel"},
        )
        second = client.post(
            f"/api/staff/{identity}/advances",
            headers=headers,
            json={"amount": "500", "note": "Travel"},
        )
        assert first.status_code == second.status_code == 201
        assert first.json() == second.json()
        assert (
            client.post(
                f"/api/staff/{identity}/advances",
                headers=headers,
                json={"amount": "700", "note": "Travel"},
            ).status_code
            == 409
        )
        with postgres() as db:
            assert db.scalar(select(func.count()).select_from(Advance)) == 1
