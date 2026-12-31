from datetime import date
from queue import Queue

import pytest
from sqlalchemy import func, select

from app.models.tables import Expense, Household, StaffMonth, User
from app.seed_demo import seed
from app.services.household import HouseholdService

pytestmark = pytest.mark.integration


def test_demo_is_real_connected_history_and_never_overwrites_an_account(postgres):
    with postgres() as db:
        assert seed(db, date(2026, 11, 8)) is True
        db.commit()
        user = db.scalar(select(User))
        old_hash = user.password_hash
        assert seed(db, date(2026, 11, 8)) is False
        assert user.password_hash == old_hash
        house = db.scalar(select(Household))
        service = HouseholdService(db, user, house, as_of=date(2026, 11, 8))
        assert db.scalar(select(func.count()).select_from(Expense)) == 198
        assert db.scalar(select(func.count(func.distinct(Expense.period)))) == 18
        assert db.scalar(select(func.count()).select_from(StaffMonth)) >= 63
        people = service.staff(date(2026, 11, 1))
        sunita = next(p for p in people if p["name"] == "Sunita Sharma")
        assert sunita["calculation"]["remaining"] == "6900"
        assert len(people) == 4


def test_seeded_local_account_can_sign_in_and_request_recovery(postgres, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.seed_demo import EMAIL, PASSWORD

    with postgres() as db, db.begin():
        seed(db, date(2026, 11, 8))
    sent = Queue()

    class Mail:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def send_message(self, message):
            sent.put(message)

    monkeypatch.setattr("app.api.auth.smtplib.SMTP", Mail)
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            headers={"origin": "http://localhost:3000"},
            json={"email": EMAIL, "password": PASSWORD},
        )
        assert response.status_code == 200, response.text
        assert response.json()["user"]["email"] == EMAIL
        recovery = client.post(
            "/api/auth/forgot-password",
            headers={"origin": "http://localhost:3000"},
            json={"email": EMAIL},
        )
        assert recovery.status_code == 202, recovery.text
        assert sent.get(timeout=5)["To"] == EMAIL
