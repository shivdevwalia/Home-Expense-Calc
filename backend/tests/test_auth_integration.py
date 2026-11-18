import re
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.tables import Household, Session, User

ORIGIN = {"origin": "http://localhost:3000"}
pytestmark = pytest.mark.integration


def signup(client, email):
    result = client.post(
        "/api/auth/signup", headers=ORIGIN, json={"email": email, "password": "safe-test-password"}
    )
    assert result.status_code == 201, result.text
    return result.json()


def test_auth_csrf_origin_and_two_account_sessions(postgres):
    with TestClient(app) as first, TestClient(app) as second:
        assert first.get("/api/auth/session").status_code == 401
        assert (
            first.post(
                "/api/auth/signup", json={"email": "a@example.com", "password": "private"}
            ).status_code
            == 403
        )
        a = signup(first, "first@example.com")
        b = signup(second, "second@example.com")
        assert a["household"]["id"] != b["household"]["id"]
        assert first.get("/api/auth/session").json()["user"]["email"] == "first@example.com"
        assert first.post("/api/auth/logout", headers=ORIGIN).status_code == 403
        assert (
            first.post(
                "/api/auth/logout", headers={**ORIGIN, "x-csrf-token": a["csrf"]}
            ).status_code
            == 200
        )
        assert first.get("/api/auth/session").status_code == 401
        assert second.get("/api/auth/session").status_code == 200
        assert (
            first.post(
                "/api/auth/login",
                headers=ORIGIN,
                json={"email": "first@example.com", "password": "wrong"},
            ).status_code
            == 401
        )
        assert (
            first.post(
                "/api/auth/login",
                headers=ORIGIN,
                json={"email": "first@example.com", "password": "safe-test-password"},
            ).status_code
            == 200
        )
        with postgres() as db:
            assert db.scalar(
                select(User).where(User.email == "first@example.com")
            ).password_hash.startswith("$argon2id$")
            assert len(db.scalars(select(Household)).all()) == 2


def test_recovery_consumes_exact_token_revokes_sessions_and_does_not_expose_link(
    postgres, monkeypatch
):
    captured = []

    class Mail:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def send_message(self, message):
            captured.append(message.get_content())

    monkeypatch.setattr("app.api.auth.smtplib.SMTP", Mail)
    with TestClient(app) as client:
        signup(client, "reset@example.com")
        response = client.post(
            "/api/auth/forgot-password", headers=ORIGIN, json={"email": "reset@example.com"}
        )
        unknown = client.post(
            "/api/auth/forgot-password", headers=ORIGIN, json={"email": "unknown@example.com"}
        )
        assert response.json() == unknown.json()
        link = re.search(r"http\S+", captured[0]).group()
        token = parse_qs(urlsplit(link).query)["token"][0]
        assert token not in response.text
        assert (
            client.post(
                "/api/auth/reset-password",
                headers=ORIGIN,
                json={"token": token, "password": "new-test-password"},
            ).status_code
            == 200
        )
        assert client.get("/api/auth/session").status_code == 401
        assert (
            client.post(
                "/api/auth/reset-password",
                headers=ORIGIN,
                json={"token": token, "password": "different-password"},
            ).status_code
            == 400
        )
        assert client.get("/api/local-mail").status_code == 404


def test_expired_session_and_validation_redaction(postgres):
    with TestClient(app) as client:
        signup(client, "expire@example.com")
        with postgres() as db:
            session = db.scalar(select(Session))
            session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            db.commit()
        assert client.get("/api/auth/session").status_code == 401
        response = client.post(
            "/api/auth/login",
            headers=ORIGIN,
            json={"email": "bad", "password": "secret-do-not-echo"},
        )
        assert response.status_code == 422
        assert "secret-do-not-echo" not in response.text
