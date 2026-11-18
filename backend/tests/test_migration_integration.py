import hashlib
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.migrate_v2 import apply_import, read_source, review
from app.models.tables import User

pytestmark = pytest.mark.integration


def fixture_data():
    salt = "11223344556677889900aabbccddeeff"
    derived = hashlib.scrypt(
        b"original-test-password", salt=salt.encode(), n=16384, r=8, p=1, dklen=64
    ).hex()
    account = {
        "id": "v2-owner",
        "email": "import@example.com",
        "password": salt + ":" + derived,
        "created_at": "2026-01-01T12:00:00Z",
    }
    data = {
        "expenses": [
            {
                "id": "e1",
                "category": "Utilities",
                "subcategory": "Electricity",
                "amount": 1200,
                "period": "2026-11",
                "date": "2026-11-01",
            }
        ],
        "staff": [
            {
                "id": "m1",
                "identity": "sunita",
                "name": "Sunita",
                "role": "Cook",
                "salary": 9000,
                "period": "2026-11",
                "active": True,
                "created": "2026-11-01",
            }
        ],
        "absences": [{"id": "a1", "identity": "sunita", "date": "2026-11-01", "deduct": True}],
        "advances": [
            {
                "id": "v1",
                "identity": "sunita",
                "amount": 1000,
                "date": "2026-10-01",
                "note": "Previous month",
            }
        ],
        "obligations": [
            {
                "id": "o1",
                "category": "Utilities",
                "subcategory": "Electricity",
                "label": "Electricity",
                "period": "2026-11",
                "amount": 1200,
                "paid": False,
            },
            {
                "id": "o2",
                "staffId": "m1",
                "label": "Cook - Sunita",
                "period": "2026-11",
                "amount": 9000,
                "paid": True,
                "paidAt": "2026-11-02T12:00:00Z",
            },
        ],
        "alerts": [{"id": "alert1", "text": "A historical dismissed alert", "dismissed": True}],
        "avatar": None,
    }
    return account, data


def test_readonly_import_reconciles_and_legacy_login_upgrades_password(postgres, tmp_path):
    account, data = fixture_data()
    source = tmp_path / "v2.sqlite"
    with sqlite3.connect(source) as db:
        db.executescript(
            "CREATE TABLE accounts(id TEXT,email TEXT,password TEXT,created_at TEXT); "
            "CREATE TABLE households(owner TEXT,data TEXT);"
        )
        db.execute("INSERT INTO accounts VALUES(?,?,?,?)", tuple(account.values()))
        db.execute("INSERT INTO households VALUES(?,?)", (account["id"], json.dumps(data)))
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    snapshot = read_source(source)
    report = review(snapshot)
    assert report["valid"]
    assert "original-test-password" not in json.dumps(report)
    assert account["password"] not in json.dumps(report)
    with postgres() as db, db.begin():
        apply_import(snapshot, db, report)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            headers={"origin": "http://localhost:3000"},
            json={"email": "import@example.com", "password": "original-test-password"},
        )
        assert response.status_code == 200, response.text
        report = client.get("/api/reports?period=2026-11").json()
        assert report["total"] == "10200.00"
        assert report["staff"][0]["calculation"]["remaining"] == "7700"
        assert client.get("/api/obligations").json()[0]["amount"] == "1200.00"
    with postgres() as db:
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$") and not user.legacy_password


def test_missing_paid_timestamp_and_duplicate_salary_are_reported_without_guessing():
    account, data = fixture_data()
    del data["obligations"][1]["paidAt"]
    result = review({"accounts": [account], "households": {account["id"]: data}})
    assert not result["valid"] and result["errors"]
    account, data = fixture_data()
    data["staff"].append({**data["staff"][0], "id": "another-monthly-id"})
    assert not review({"accounts": [account], "households": {account["id"]: data}})["valid"]
