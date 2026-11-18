"""Read-only V2 SQLite -> new local PostgreSQL import. Dry run is the default."""

import argparse
import base64
import hashlib
import json
import sqlite3
from datetime import UTC, date, datetime
from io import BytesIO
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.core.config import ROOT, settings
from app.core.db import session_factory
from app.models.tables import (
    Absence,
    Advance,
    Alert,
    AuditEvent,
    Category,
    Expense,
    Household,
    Obligation,
    Payment,
    Staff,
    StaffMonth,
    Subcategory,
    User,
)
from app.services.catalog import CATALOG
from app.services.finance import ZERO, money
from app.services.household import serial


def mapped(owner, kind, source):
    return uuid5(NAMESPACE_URL, f"home-expense-v2:{owner}:{kind}:{source}")


def month(value):
    parsed = date.fromisoformat(str(value) + "-01")
    if parsed.strftime("%Y-%m") != value:
        raise ValueError("Invalid period")
    return parsed


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def read_source(path: Path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        db.row_factory = sqlite3.Row
        accounts = [
            dict(row) for row in db.execute("SELECT id,email,password,created_at FROM accounts")
        ]
        households = {
            row["owner"]: json.loads(row["data"])
            for row in db.execute("SELECT owner,data FROM households")
        }
        db.rollback()
    return {"accounts": accounts, "households": households}


def review(snapshot):
    report = {
        "valid": True,
        "applied": False,
        "accounts": len(snapshot["accounts"]),
        "counts": {},
        "errors": [],
        "warnings": [],
        "excluded": ["sessions", "recovery tokens", "local recovery emails"],
        "period_totals": {},
    }
    emails = set()
    for account in snapshot["accounts"]:
        owner, email = account["id"], account["email"].strip().lower()
        reference = hashlib.sha256(str(owner).encode()).hexdigest()[:12]
        data = snapshot["households"].get(owner, {})
        try:
            if email in emails:
                raise ValueError("Duplicate normalized account email")
            emails.add(email)
            salt, derived = account["password"].split(":")
            if len(bytes.fromhex(salt)) != 16 or len(bytes.fromhex(derived)) != 64:
                raise ValueError("Unsupported legacy password format; explicit reset policy needed")
            timestamp(account["created_at"])
            totals, expense_keys, salary_keys, absence_keys = {}, set(), set(), set()
            staff = {str(x["id"]): x for x in data.get("staff", [])}
            identities = {str(x["identity"]) for x in staff.values()}
            for kind in ["expenses", "staff", "absences", "advances", "obligations", "alerts"]:
                records = data.get(kind, [])
                if len({str(x["id"]) for x in records}) != len(records):
                    raise ValueError(f"Duplicate IDs in {kind}")
                report["counts"][kind] = report["counts"].get(kind, 0) + len(records)
            for item in data.get("expenses", []):
                amount = money(str(item["amount"]))
                p = month(item["period"])
                date.fromisoformat(item["date"])
                key = (item["category"], item["subcategory"], p)
                if key in expense_keys or item["category"] == "Household Help":
                    raise ValueError("Duplicate monthly expense or salary stored as an expense")
                expense_keys.add(key)
                totals[item["period"]] = totals.get(item["period"], ZERO) + amount
            identity_profiles = {}
            for item in staff.values():
                p = month(item["period"])
                date.fromisoformat(item["created"])
                if item.get("endDate"):
                    date.fromisoformat(item["endDate"])
                profile = (item["name"], item["role"])
                if identity_profiles.setdefault(item["identity"], profile) != profile:
                    raise ValueError(
                        "Lasting identity has conflicting names/roles; reconcile first"
                    )
                key = (item["identity"], p)
                if key in salary_keys:
                    raise ValueError(
                        "Multiple monthly records for one identity need reconciliation"
                    )
                salary_keys.add(key)
                salary = money(str(item["salary"]))
                if item["active"]:
                    totals[item["period"]] = totals.get(item["period"], ZERO) + salary
            for item in data.get("absences", []):
                key = (item["identity"], item["date"])
                date.fromisoformat(item["date"])
                if str(item["identity"]) not in identities or key in absence_keys:
                    raise ValueError("Orphan or duplicate absence")
                absence_keys.add(key)
            for item in data.get("advances", []):
                if str(item["identity"]) not in identities or money(str(item["amount"])) <= 0:
                    raise ValueError("Orphan or nonpositive advance")
                date.fromisoformat(item["date"])
                if len(item.get("note", "")) > 300:
                    raise ValueError("Advance note exceeds target limit")
            for item in data.get("obligations", []):
                money(str(item["amount"]))
                month(item["period"])
                if item.get("staffId") and str(item["staffId"]) not in staff:
                    raise ValueError("Orphan staff obligation")
                if not item.get("staffId") and not item.get("subcategory"):
                    raise ValueError("Utility obligation has no source subcategory")
                if item.get("paid"):
                    if not item.get("paidAt"):
                        raise ValueError(
                            "Paid obligation lacks timestamp; do not invent payment dates"
                        )
                    timestamp(item["paidAt"])
            if data.get("avatar"):
                decode_avatar(data["avatar"])
            report["period_totals"][reference] = serial(totals)
        except (ValueError, KeyError, TypeError, ArithmeticError, OSError):
            # Do not echo raw fields, password hashes, emails or malformed values into reports.
            report["errors"].append(
                {
                    "account_reference": reference,
                    "reason": (
                        "Source validation failed for schema, money, identity or history. "
                        "Inspect privately before import."
                    ),
                }
            )
    report["valid"] = not report["errors"]
    report["warnings"] = [
        "All-time advance and original-obligation rules are preserved.",
        "No sessions, reset tokens or insecure recovery inbox messages are migrated.",
        "Retained source history excludes data that V2 already permanently deleted.",
        "Imported accounts retain scrypt verification and upgrade to Argon2id on next login.",
        "Target timezone uses HOUSEHOLD_TIMEZONE; V2 has no explicit timezone field.",
    ]
    return report


def decode_avatar(value):
    prefix, raw = value.split(",", 1)
    if prefix not in {"data:image/jpeg;base64", "data:image/png;base64", "data:image/webp;base64"}:
        raise ValueError("Unsupported avatar")
    contents = base64.b64decode(raw, validate=True)
    if len(contents) > 2 * 1024 * 1024:
        raise ValueError("Oversize avatar")
    image = Image.open(BytesIO(contents))
    if image.width * image.height > 4_000_000:
        raise ValueError("Avatar needs explicit size reconciliation")
    image.load()
    image.thumbnail((512, 512))
    output = BytesIO()
    image.convert("RGB").save(output, format="WEBP", quality=85)
    return output.getvalue()


def apply_import(snapshot, db, report):
    if not report["valid"]:
        raise ValueError("Resolve dry-run validation failures before importing")
    source_hash = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    for account in snapshot["accounts"]:
        owner, data = account["id"], snapshot["households"].get(account["id"], {})
        user_id, house_id = mapped(owner, "user", owner), mapped(owner, "household", owner)
        if db.get(User, user_id) or db.scalar(
            select(User).where(User.email == account["email"].strip().lower())
        ):
            raise ValueError("Destination account already exists; refusing to overwrite or merge")
        user = User(
            id=user_id,
            email=account["email"].strip().lower(),
            password_hash=account["password"],
            legacy_password=True,
            created_at=timestamp(account["created_at"]),
        )
        if data.get("avatar"):
            user.avatar, user.avatar_mime = decode_avatar(data["avatar"]), "image/webp"
        db.add(user)
        db.flush()
        db.add(Household(id=house_id, owner_id=user_id, timezone=settings().household_timezone))
        db.flush()
        catalog = {k: set(v) for k, v in CATALOG.items()}
        for item in data.get("expenses", []):
            catalog.setdefault(item["category"], set()).add(item["subcategory"])
        for item in data.get("staff", []):
            catalog["Household Help"].add(item["role"])
        for item in data.get("obligations", []):
            if not item.get("staffId"):
                catalog.setdefault("Utilities", set()).add(item["subcategory"])
        sub_ids = {}
        for category, children in catalog.items():
            category_id = mapped(owner, "category", category)
            db.add(Category(id=category_id, household_id=house_id, name=category))
            db.flush()
            for child in children:
                identifier = mapped(owner, "subcategory", category + ":" + child)
                sub_ids[(category, child)] = identifier
                db.add(
                    Subcategory(
                        id=identifier, household_id=house_id, category_id=category_id, name=child
                    )
                )
        db.flush()
        identities = {}
        for item in data.get("staff", []):
            if item["identity"] not in identities:
                identifier = mapped(owner, "staff", item["identity"])
                identities[item["identity"]] = identifier
                db.add(
                    Staff(
                        id=identifier,
                        household_id=house_id,
                        role_id=sub_ids[("Household Help", item["role"])],
                        name=item["name"],
                        normalized_name=item["name"].strip().casefold(),
                    )
                )
        db.flush()
        for item in data.get("staff", []):
            db.add(
                StaffMonth(
                    id=mapped(owner, "staff_month", item["id"]),
                    household_id=house_id,
                    staff_id=identities[item["identity"]],
                    period=month(item["period"]),
                    salary=money(str(item["salary"])),
                    active=item["active"],
                    employed_from=date.fromisoformat(item["created"]),
                    ended_on=date.fromisoformat(item["endDate"]) if item.get("endDate") else None,
                )
            )
        for item in data.get("expenses", []):
            db.add(
                Expense(
                    id=mapped(owner, "expense", item["id"]),
                    household_id=house_id,
                    subcategory_id=sub_ids[(item["category"], item["subcategory"])],
                    period=month(item["period"]),
                    amount=money(str(item["amount"])),
                    recorded_on=date.fromisoformat(item["date"]),
                )
            )
        db.flush()
        for item in data.get("absences", []):
            db.add(
                Absence(
                    id=mapped(owner, "absence", item["id"]),
                    household_id=house_id,
                    staff_id=identities[item["identity"]],
                    day=date.fromisoformat(item["date"]),
                    deduct=item["deduct"],
                )
            )
        for item in data.get("advances", []):
            db.add(
                Advance(
                    id=mapped(owner, "advance", item["id"]),
                    household_id=house_id,
                    staff_id=identities[item["identity"]],
                    amount=money(str(item["amount"])),
                    given_on=date.fromisoformat(item["date"]),
                    note=item.get("note", ""),
                )
            )
        for item in data.get("obligations", []):
            paid = timestamp(item["paidAt"]) if item.get("paid") else None
            identifier = mapped(owner, "obligation", item["id"])
            db.add(
                Obligation(
                    id=identifier,
                    household_id=house_id,
                    subcategory_id=None
                    if item.get("staffId")
                    else sub_ids[("Utilities", item["subcategory"])],
                    staff_month_id=mapped(owner, "staff_month", item["staffId"])
                    if item.get("staffId")
                    else None,
                    period=month(item["period"]),
                    label=item["label"],
                    amount=money(str(item["amount"])),
                    paid_at=paid,
                )
            )
            db.flush()
            if paid:
                db.add(
                    Payment(
                        id=mapped(owner, "payment", item["id"]),
                        household_id=house_id,
                        obligation_id=identifier,
                        amount=money(str(item["amount"])),
                        paid_at=paid,
                    )
                )
        for item in data.get("alerts", []):
            db.add(
                Alert(
                    id=mapped(owner, "alert", item["id"]),
                    household_id=house_id,
                    text=item["text"],
                    staff_name=item.get("staffName"),
                    dismissed=item["dismissed"],
                )
            )
        db.flush()
        from app.services.household import HouseholdService

        service = HouseholdService(db, user, db.get(Household, house_id))
        reference = hashlib.sha256(str(owner).encode()).hexdigest()[:12]
        for period, expected in report["period_totals"][reference].items():
            from decimal import Decimal

            if service.period_total(month(period))[0] != Decimal(expected):
                raise ValueError("Imported period totals failed reconciliation")
        source_unpaid = sum(
            (money(str(x["amount"])) for x in data.get("obligations", []) if not x.get("paid")),
            ZERO,
        )
        target_unpaid = db.scalar(
            select(func.coalesce(func.sum(Obligation.amount), 0)).where(
                Obligation.household_id == house_id, Obligation.paid_at.is_(None)
            )
        )
        if source_unpaid != target_unpaid:
            raise ValueError("Imported unpaid obligations failed reconciliation")
        db.add(
            AuditEvent(
                household_id=house_id,
                user_id=user_id,
                action="import.v2",
                record_id=house_id,
                after={
                    "source_hash": source_hash,
                    "source_account_reference": reference,
                    "period_totals_reconciled": True,
                    "unpaid_reconciled": True,
                    "source_ids": {
                        kind: {
                            str(x["id"]): str(mapped(owner, mapped_kind, x["id"]))
                            for x in data.get(kind, [])
                        }
                        for kind, mapped_kind in [
                            ("expenses", "expense"),
                            ("staff", "staff_month"),
                            ("absences", "absence"),
                            ("advances", "advance"),
                            ("obligations", "obligation"),
                        ]
                    },
                },
            )
        )
    db.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Import into a new local V3 destination; source stays read-only",
    )
    parser.add_argument(
        "--report", type=Path, default=ROOT / "migration-reports" / "v2-review.json"
    )
    args = parser.parse_args()
    report = review(snapshot := read_source(args.source))
    if args.apply and report["valid"]:
        target = make_url(settings().database_url.get_secret_value())
        if target.host not in {"localhost", "127.0.0.1"} or not target.database.endswith("_v3"):
            raise ValueError("Importer only applies to an explicit local *_v3 database")
        try:
            with session_factory()() as db, db.begin():
                apply_import(snapshot, db, report)
            report["applied"] = True
        except Exception:
            report["valid"] = False
            report["errors"].append(
                {
                    "reason": (
                        "Destination import failed; transaction rolled back. "
                        "Inspect privately; source was unchanged."
                    )
                }
            )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(serial(report), indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "applied": report["applied"],
                "accounts": report["accounts"],
                "errors": len(report["errors"]),
                "report": str(args.report),
            }
        )
    )
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
