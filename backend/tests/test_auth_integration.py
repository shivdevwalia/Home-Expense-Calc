import itertools
import re
import smtplib
import threading
import time
from datetime import UTC, datetime, timedelta
from queue import Queue
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.api import auth
from app.core.security import digest
from app.main import app
from app.models.tables import Household, PasswordReset, RateWindow, Session, User

ORIGIN = {"origin": "http://localhost:3000"}
OLD = "previously-emailed-recovery-link-token"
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
    captured = Queue()

    class Mail:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def send_message(self, message):
            captured.put(message.get_content())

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
        link = re.search(r"http\S+", captured.get(timeout=5)).group()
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


class MailServer:
    """Fake SMTP whose deliveries hang until the test settles them, in any order."""

    def __init__(self):
        self.arrived = Queue()

    def __call__(self, *args, **kwargs):
        return Connection(self)

    def next(self):
        return self.arrived.get(timeout=5)


class Connection:
    def __init__(self, server):
        self.server, self.done = server, threading.Event()
        self.error = self.quit_error = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        if self.quit_error and not args[0]:
            raise self.quit_error

    def send_message(self, message):
        self.token = re.search(r"token=(\S+)", message.get_content()).group(1)
        self.thread = threading.current_thread()
        self.server.arrived.put(self)
        assert self.done.wait(30)
        if self.error:
            raise self.error

    def settle(self, error=None, quit_error=None):
        self.error, self.quit_error = error, quit_error
        self.done.set()
        self.thread.join(10)
        assert not self.thread.is_alive()


@pytest.fixture
def mail(monkeypatch):
    server = MailServer()
    monkeypatch.setattr("app.api.auth.smtplib.SMTP", server)
    return server


def forgot(client, email="reset@example.com"):
    return client.post("/api/auth/forgot-password", headers=ORIGIN, json={"email": email})


def live_links(factory):
    with factory() as db:
        return set(db.scalars(select(PasswordReset.token_hash)))


def previous_link(factory):
    """A link that was emailed earlier; forgets older test state."""
    with factory() as db:
        db.execute(delete(RateWindow))
        db.execute(delete(PasswordReset))
        user = db.scalar(select(User))
        expires = datetime.now(UTC) + timedelta(minutes=30)
        db.add(PasswordReset(token_hash=digest(OLD), user_id=user.id, expires_at=expires))
        db.commit()
    return digest(OLD)


def reset_status(client, token):
    return client.post(
        "/api/auth/reset-password",
        headers=ORIGIN,
        json={"token": token, "password": "new-test-password"},
    ).status_code


def test_newest_delivered_link_works_in_any_completion_order(postgres, mail):
    with TestClient(app) as client:
        signup(client, "reset@example.com")
        for order in itertools.permutations(range(3)):
            for outcomes in itertools.product((True, False), repeat=3):
                previous = previous_link(postgres)
                sending = []
                for _ in range(3):
                    assert forgot(client).status_code == 202
                    sending.append(mail.next())
                    time.sleep(0.001)
                links = [digest(delivery.token) for delivery in sending]
                assert live_links(postgres) == {previous, *links}
                newest = -1
                for index in order:
                    sending[index].settle(None if outcomes[index] else OSError("down"))
                    if outcomes[index]:
                        newest = max(newest, index)
                    # The newest emailed link works at every step, not only at the end.
                    assert (previous if newest < 0 else links[newest]) in live_links(postgres)
                expected = previous if newest < 0 else links[newest]
                assert live_links(postgres) == {expected}, (order, outcomes)
        # The last round failed every delivery: only the link emailed before it is usable.
        assert reset_status(client, sending[2].token) == 400
        assert reset_status(client, OLD) == 200


def test_hung_mail_server_holds_no_connection_and_password_reset_ends_pending_links(postgres, mail):
    with TestClient(app) as client:
        signup(client, "reset@example.com")
        previous = previous_link(postgres)
        assert forgot(client).status_code == 202
        first = mail.next()
        assert postgres.kw["bind"].pool.checkedout() == 0
        assert first.thread.daemon  # Process exit never waits for the mail server.
        forgot(client)
        second = mail.next()
        # A reset in progress locks the row it consumes; the delivery must not wait for it.
        with postgres() as db:
            db.scalar(
                select(PasswordReset).where(PasswordReset.token_hash == previous).with_for_update()
            )
            first.settle()
        assert digest(first.token) in live_links(postgres)
        assert reset_status(client, first.token) == 200
        second.settle()
        assert reset_status(client, second.token) == 400


def test_full_delivery_slots_answer_normally_and_keep_the_emailed_link(postgres, mail, monkeypatch):
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(auth, "deliveries", slots)
    with TestClient(app, raise_server_exceptions=False) as client:
        signup(client, "reset@example.com")
        previous = previous_link(postgres)
        accepted = forgot(client)
        hung = mail.next()
        dropped = forgot(client)
        assert (dropped.status_code, dropped.json()) == (202, accepted.json())
        assert live_links(postgres) == {previous, digest(hung.token)}
        assert mail.arrived.empty()
        hung.settle(TimeoutError())
        assert live_links(postgres) == {previous}
        # A request that fails before its delivery starts gives the slot back and stores nothing.
        with monkeypatch.context() as broken:
            broken.setattr(auth, "EmailMessage", None)
            assert forgot(client).status_code == 500
        assert live_links(postgres) == {previous}
        assert forgot(client).status_code == 202
        delivered = mail.next()
        delivered.settle()
        assert live_links(postgres) == {digest(delivered.token)}
        assert slots.acquire(blocking=False)


def test_delivery_errors_are_never_logged_and_accepted_mail_keeps_its_link(
    postgres, mail, caplog, capfd
):
    with TestClient(app) as client:
        signup(client, "reset@example.com")
        previous = previous_link(postgres)
        for kind in (OSError, smtplib.SMTPException, ValueError):
            response = forgot(client)
            delivery = mail.next()
            delivery.settle(kind("private-mail-error " + delivery.token))
            assert live_links(postgres) == {previous}
            output = "".join(capfd.readouterr()) + caplog.text + response.text
            assert delivery.token not in output and "private-mail-error" not in output
        # The server accepted the message; failing to say goodbye does not undo that.
        forgot(client)
        delivery = mail.next()
        delivery.settle(quit_error=OSError("gone"))
        assert live_links(postgres) == {digest(delivery.token)}


@pytest.mark.parametrize("email", ["reset@example.com", "unknown@example.com"])
def test_recovery_limit_is_the_same_for_known_and_unknown_accounts(postgres, mail, email):
    with TestClient(app) as client:
        signup(client, "reset@example.com")
        answers = [forgot(client, email) for _ in range(11)]
        assert [answer.status_code for answer in answers] == [202] * 10 + [429]
        assert {answer.text for answer in answers[:10]} == {
            '{"message":"If that account exists, a recovery email will arrive shortly."}'
        }
        for _ in range(10 if email == "reset@example.com" else 0):
            mail.next().settle()
