import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.db import get_db, get_stream_db
from app.models.tables import Household, Session, User

passwords = PasswordHash.recommended()
DUMMY_PASSWORD = passwords.hash(secrets.token_urlsafe(32))


def digest(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def verify_password(password: str, user: User | None) -> bool:
    if not user:
        passwords.verify(password, DUMMY_PASSWORD)
        return False
    if not user.legacy_password:
        return passwords.verify(password, user.password_hash)
    try:
        salt, expected = user.password_hash.split(":")
        actual = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64)
        return secrets.compare_digest(actual, bytes.fromhex(expected))
    except (ValueError, TypeError):
        return False


def create_session(db: DbSession, response: Response, user: User) -> str:
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    duration = settings().session_days * 86400
    db.add(
        Session(
            token_hash=digest(token),
            user_id=user.id,
            csrf_hash=digest(csrf),
            expires_at=datetime.now(UTC) + timedelta(seconds=duration),
        )
    )
    response.set_cookie(
        "hx_session",
        token,
        httponly=True,
        secure=settings().cookie_secure,
        samesite="strict",
        max_age=duration,
        path="/",
    )
    response.set_cookie(
        "hx_csrf",
        csrf,
        httponly=False,
        secure=settings().cookie_secure,
        samesite="strict",
        max_age=duration,
        path="/",
    )
    return csrf


def authenticated(
    request: Request, db: DbSession = Depends(get_db, scope="function")
) -> tuple[User, Household]:
    token = request.cookies.get("hx_session", "")
    # Outer joins: a live session missing its user or household still gets the CSRF check first.
    row = (
        db.execute(
            select(Session, User, Household)
            .outerjoin(User, User.id == Session.user_id)
            .outerjoin(Household, Household.owner_id == Session.user_id)
            .where(Session.token_hash == digest(token))
        ).first()
        if token
        else None
    )
    session, user, household = row or (None, None, None)
    if not session or session.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Sign in to continue")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf = request.headers.get("x-csrf-token", "")
        if not csrf or not secrets.compare_digest(digest(csrf), session.csrf_hash):
            raise HTTPException(403, "Invalid CSRF token")
    if not user or not household:
        raise HTTPException(401, "Sign in to continue")
    return user, household


def authenticated_stream(
    request: Request, db: DbSession = Depends(get_stream_db, scope="request")
) -> tuple[User, Household]:
    return authenticated(request, db)
