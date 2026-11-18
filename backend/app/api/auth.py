import secrets
import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.db import get_db
from app.core.security import authenticated, create_session, digest, passwords, verify_password
from app.models.tables import Household, PasswordReset, Session, User
from app.schemas.auth import Credentials, LoginCredentials, RecoveryRequest, ResetRequest
from app.services.catalog import seed_catalog
from app.services.rate_limit import limit

router = APIRouter(prefix="/auth", tags=["authentication"])


def session_response(user, household, csrf):
    return {
        "user": {"id": str(user.id), "email": user.email},
        "household": {"id": str(household.id), "timezone": household.timezone},
        "csrf": csrf,
    }


@router.post("/signup", status_code=201)
def signup(
    body: Credentials,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db, scope="function"),
):
    limit(db, "signup:" + (request.client.host if request.client else "unknown"), 15)
    if len(body.password) < 8:
        raise HTTPException(422, "Use at least eight characters for your password")
    user = User(email=body.email, password_hash=passwords.hash(body.password))
    db.add(user)
    try:
        db.flush()
        household = Household(owner_id=user.id, timezone=settings().household_timezone)
        db.add(household)
        db.flush()
        seed_catalog(db, household.id)
        csrf = create_session(db, response, user)
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Unable to create an account with that email") from None
    return session_response(user, household, csrf)


@router.post("/login")
def login(
    body: LoginCredentials,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db, scope="function"),
):
    limit(db, "login-ip:" + (request.client.host if request.client else "unknown"))
    limit(db, "login-account:" + body.email)
    user = db.scalar(select(User).where(User.email == body.email))
    valid = verify_password(body.password, user)
    if not user or not valid:
        raise HTTPException(401, "Incorrect email or password")
    if user.legacy_password:
        user.password_hash, user.legacy_password = passwords.hash(body.password), False
    household = db.scalar(select(Household).where(Household.owner_id == user.id))
    csrf = create_session(db, response, user)
    return session_response(user, household, csrf)


@router.get("/session")
def session(request: Request, context=Depends(authenticated, scope="function")):
    return session_response(*context, request.cookies.get("hx_csrf", ""))


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    context=Depends(authenticated, scope="function"),
    db: DbSession = Depends(get_db, scope="function"),
):
    db.execute(delete(Session).where(Session.token_hash == digest(request.cookies["hx_session"])))
    response.delete_cookie("hx_session", path="/")
    response.delete_cookie("hx_csrf", path="/")
    return {"ok": True}


@router.post("/forgot-password", status_code=202)
def forgot(
    body: RecoveryRequest, request: Request, db: DbSession = Depends(get_db, scope="function")
):
    limit(db, "recovery-ip:" + (request.client.host if request.client else "unknown"), 10)
    user = db.scalar(select(User).where(User.email == str(body.email).strip().lower()))
    if user:
        raw = secrets.token_urlsafe(32)
        db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
        db.add(
            PasswordReset(
                token_hash=digest(raw),
                user_id=user.id,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = (
            settings().mail_from,
            user.email,
            "Reset your password",
        )
        message.set_content(settings().public_origin + "/reset-password?token=" + raw)
        try:
            with smtplib.SMTP(settings().smtp_host, settings().smtp_port, timeout=10) as smtp:
                if settings().environment != "development":
                    smtp.starttls()
                if settings().smtp_username:
                    smtp.login(
                        settings().smtp_username, settings().smtp_password.get_secret_value()
                    )
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException):
            db.rollback()
            # Uniform response; never return delivery internals or a live recovery link.
    return {"message": "If that account exists, a recovery email will arrive shortly."}


@router.post("/reset-password")
def reset(
    body: ResetRequest,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db, scope="function"),
):
    limit(db, "reset:" + (request.client.host if request.client else "unknown"), 15)
    token = db.scalar(
        select(PasswordReset)
        .where(PasswordReset.token_hash == digest(body.token))
        .with_for_update()
    )
    if not token or token.expires_at <= datetime.now(UTC):
        raise HTTPException(400, "Recovery link is invalid or expired")
    user = db.get(User, token.user_id)
    user.password_hash = passwords.hash(body.password)
    user.legacy_password = False
    db.execute(delete(Session).where(Session.user_id == user.id))
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    response.delete_cookie("hx_session", path="/")
    response.delete_cookie("hx_csrf", path="/")
    return {"ok": True}
