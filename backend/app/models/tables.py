"""Normalized PostgreSQL models. Composite references preserve household boundaries."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Row:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Tenant(Row):
    household_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("households.id"), index=True)


def scoped_reference(field: str, target: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["household_id", field], [f"{target}.household_id", f"{target}.id"])


class User(Row, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    legacy_password: Mapped[bool] = mapped_column(Boolean, default=False)
    avatar: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    avatar_mime: Mapped[str | None] = mapped_column(String(30))


class Household(Row, Base):
    __tablename__ = "households"
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    timezone: Mapped[str] = mapped_column(String(80), default="America/Toronto")


class Session(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    csrf_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class PasswordReset(Base):
    __tablename__ = "password_resets"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RateWindow(Base):
    __tablename__ = "rate_windows"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    count: Mapped[int] = mapped_column(Integer, default=0)


class Category(Tenant, Base):
    __tablename__ = "categories"
    name: Mapped[str] = mapped_column(String(100))
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        UniqueConstraint("household_id", "name"),
    )


class Subcategory(Tenant, Base):
    __tablename__ = "subcategories"
    category_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(100))
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("category_id", "categories"),
        UniqueConstraint("household_id", "category_id", "name"),
    )


class Expense(Tenant, Base):
    __tablename__ = "monthly_expenses"
    subcategory_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    period: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    recorded_on: Mapped[date] = mapped_column(Date)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("subcategory_id", "subcategories"),
        UniqueConstraint("household_id", "subcategory_id", "period"),
        CheckConstraint("amount >= 0"),
        CheckConstraint("EXTRACT(DAY FROM period) = 1"),
    )


class Staff(Tenant, Base):
    __tablename__ = "staff"
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(100))
    normalized_name: Mapped[str] = mapped_column(String(100))
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("role_id", "subcategories"),
    )


class StaffMonth(Tenant, Base):
    __tablename__ = "staff_months"
    staff_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    period: Mapped[date] = mapped_column(Date, index=True)
    salary: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    employed_from: Mapped[date] = mapped_column(Date)
    ended_on: Mapped[date | None] = mapped_column(Date)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("staff_id", "staff"),
        UniqueConstraint("household_id", "staff_id", "period"),
        CheckConstraint("salary >= 0"),
        CheckConstraint("EXTRACT(DAY FROM period) = 1"),
    )


class Absence(Tenant, Base):
    __tablename__ = "absences"
    staff_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    day: Mapped[date] = mapped_column(Date, index=True)
    deduct: Mapped[bool] = mapped_column(Boolean)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("staff_id", "staff"),
        UniqueConstraint("household_id", "staff_id", "day"),
    )


class Advance(Tenant, Base):
    __tablename__ = "advances"
    staff_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    note: Mapped[str] = mapped_column(String(300), default="")
    given_on: Mapped[date] = mapped_column(Date)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("staff_id", "staff"),
        CheckConstraint("amount > 0"),
    )


class Obligation(Tenant, Base):
    __tablename__ = "obligations"
    subcategory_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    staff_month_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    period: Mapped[date] = mapped_column(Date, index=True)
    label: Mapped[str] = mapped_column(String(300))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("subcategory_id", "subcategories"),
        scoped_reference("staff_month_id", "staff_months"),
        CheckConstraint("amount >= 0"),
        CheckConstraint("(subcategory_id IS NULL) <> (staff_month_id IS NULL)"),
    )


class Payment(Tenant, Base):
    __tablename__ = "payments"
    obligation_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("obligation_id", "obligations"),
        UniqueConstraint("household_id", "obligation_id"),
        CheckConstraint("amount >= 0"),
    )


class Alert(Tenant, Base):
    __tablename__ = "alerts"
    text: Mapped[str] = mapped_column(String(1000))
    staff_name: Mapped[str | None] = mapped_column(String(100))
    dismissed: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        UniqueConstraint("household_id", "text"),
    )


class Conversation(Tenant, Base):
    __tablename__ = "conversations"
    title: Mapped[str] = mapped_column(String(200), default="Household conversation")
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (UniqueConstraint("household_id", "id"),)


class Message(Tenant, Base):
    __tablename__ = "messages"
    conversation_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("conversation_id", "conversations"),
        CheckConstraint("role IN ('user','assistant','tool')"),
    )


class Approval(Tenant, Base):
    __tablename__ = "approvals"
    conversation_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    action_set: Mapped[dict] = mapped_column(JSONB)
    digest: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("conversation_id", "conversations"),
        CheckConstraint(
            "status IN ('pending','approved','cancelled','executed','expired','stale')"
        ),
    )


class ActionReceipt(Tenant, Base):
    __tablename__ = "action_receipts"
    approval_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    result: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        scoped_reference("approval_id", "approvals"),
        UniqueConstraint("household_id", "approval_id"),
    )


class AuditEvent(Tenant, Base):
    __tablename__ = "audit_events"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(80))
    record_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("household_id", "id"),)


class OperationReceipt(Tenant, Base):
    __tablename__ = "operation_receipts"
    key: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("household_id", "id"),
        UniqueConstraint("household_id", "key"),
    )
