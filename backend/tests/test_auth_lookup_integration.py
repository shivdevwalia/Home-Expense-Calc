"""The signed-in lookup: one query, no avatar bytes, unchanged errors, identities and locks."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, event, inspect, select, text, update
from sqlalchemy.exc import OperationalError

from app.core.security import authenticated
from app.main import app
from app.models.tables import Household, Session, User
from app.services.household import HouseholdService

ORIGIN = {"origin": "http://localhost:3000"}
pytestmark = pytest.mark.integration


def signup(client, email="lookup@example.com"):
    result = client.post(
        "/api/auth/signup", headers=ORIGIN, json={"email": email, "password": "safe-test-password"}
    )
    assert result.status_code == 201, result.text
    return {**ORIGIN, "x-csrf-token": result.json()["csrf"]}


def save_avatar(client, headers):
    buffer = BytesIO()
    Image.new("RGB", (20, 20), (120, 150, 90)).save(buffer, format="PNG")
    result = client.put(
        "/api/profile/avatar",
        headers=headers,
        files={"file": ("avatar.png", buffer.getvalue(), "image/png")},
    )
    assert result.status_code == 200, result.text


def request_with(client):
    cookie = "hx_session=" + client.cookies["hx_session"]
    return Request({"type": "http", "method": "GET", "headers": [(b"cookie", cookie.encode())]})


def statements_on(db):
    seen = []
    event.listen(
        db.connection(),
        "before_cursor_execute",
        lambda _conn, _cursor, statement, *_: seen.append(statement),
    )
    return seen


def test_lookup_is_one_query_without_avatar_and_keeps_identity_and_locks(postgres):
    with TestClient(app) as client:
        signup(client, "other@example.com")
        client.cookies.clear()
        save_avatar(client, signup(client))
        with postgres() as db, postgres() as rival:
            seen = statements_on(db)
            user, household = authenticated(request_with(client), db)
            assert user.email == "lookup@example.com"
            assert household.owner_id == user.id
            assert len(seen) == 1
            assert "users.avatar_mime" in seen[0]
            assert not re.search(r"users\.avatar\b", seen[0])
            assert "avatar" in inspect(user).unloaded

            # The lookup takes no row lock; the service still locks the household it was given.
            nowait = (
                select(Household).where(Household.id == household.id).with_for_update(nowait=True)
            )
            assert rival.scalar(nowait) is not None
            rival.rollback()
            service = HouseholdService(db, user, household)
            service.lock()
            assert db.get(User, user.id) is service.user
            assert db.get(Household, household.id) is service.household
            with pytest.raises(OperationalError):
                rival.scalar(nowait)
            rival.rollback()

            # Loaded on demand while the session is open.
            assert user.avatar.startswith(b"RIFF")


@pytest.mark.parametrize("missing", ["cookie", "session", "expired", "household", "user"])
def test_lookup_failures_keep_status_and_csrf_order(postgres, missing):
    with TestClient(app) as client:
        headers = signup(client)
        with postgres() as db:
            if missing == "cookie":
                client.cookies.delete("hx_session")
            elif missing == "session":
                db.execute(delete(Session))
            elif missing == "expired":
                db.execute(
                    update(Session).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
                )
            elif missing == "household":
                db.execute(text("DELETE FROM subcategories"))
                db.execute(text("DELETE FROM categories"))
                db.execute(delete(Household))
            else:
                # Foreign keys prevent this today; the guard must hold without them.
                db.execute(text("ALTER TABLE sessions DROP CONSTRAINT sessions_user_id_fkey"))
                db.execute(text("ALTER TABLE households DROP CONSTRAINT households_owner_id_fkey"))
                db.execute(delete(User))
            db.commit()
        read = client.get("/api/auth/session")
        assert (read.status_code, read.json()["detail"]) == (401, "Sign in to continue")
        # A dead session is reported before CSRF; a missing user or household only after it.
        bad_csrf = 403 if missing in {"household", "user"} else 401
        for token, status in (("wrong", bad_csrf), (headers["x-csrf-token"], 401)):
            write = client.delete("/api/profile/avatar", headers={**ORIGIN, "x-csrf-token": token})
            assert write.status_code == status


def test_unknown_token_is_rejected(postgres):
    with postgres() as db, pytest.raises(HTTPException) as error:
        cookie = f"hx_session={uuid.uuid4().hex}".encode()
        authenticated(
            Request({"type": "http", "method": "GET", "headers": [(b"cookie", cookie)]}), db
        )
    assert error.value.status_code == 401


def test_avatar_endpoints_replace_and_remove_an_unloaded_avatar(postgres):
    with TestClient(app) as client:
        headers = signup(client)
        for _ in range(2):  # The second upload replaces a stored avatar that was never loaded.
            save_avatar(client, headers)
            assert client.get("/api/profile/avatar").content.startswith(b"RIFF")
        assert client.delete("/api/profile/avatar", headers=headers).status_code == 200
        with postgres() as db:
            assert db.execute(select(User.avatar, User.avatar_mime)).one() == (None, None)
        assert client.get("/api/profile/avatar").status_code == 404
        assert client.delete("/api/profile/avatar", headers=headers).status_code == 200
