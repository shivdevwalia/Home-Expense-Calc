from datetime import date
from decimal import Decimal

import pytest
from pydantic import SecretStr

from app.agents.fast_reads import direct_read, plan_reads, rupees
from app.core.config import Settings
from app.services.catalog import CATALOG

JANUARY = date(2027, 1, 1)
NAMES = [
    {"name": name, "subcategories": [{"name": child} for child in children]}
    for name, children in CATALOG.items()
]


def plan(question, **kwargs):
    return [
        (r["operation"], r.get("period") or r.get("periods"), r.get("category"))
        for r in plan_reads(question, JANUARY, NAMES, **kwargs)
    ]


@pytest.mark.parametrize(
    "question, expected",
    [
        ("Add 200 to groceries", [("expenses", "2027-01", None)]),
        ("for meera remove all the absences for this month", [("staff", "2027-01", None)]),
        ("add melika as my housekeeper, 2 rs per month", [("staff", "2027-01", None)]),
        ("Mark my Internet bill paid", [("expenses", "2027-01", None), ("unpaid", None, None)]),
        ("What did I spend in November?", [("expenses", "2026-11", None)]),
        (
            "How much did I spend this month? Compare groceries this month versus last month",
            [("compare", ["2026-12", "2027-01"], "Groceries"), ("expenses", "2027-01", None)],
        ),
        ("Expenses in may", [("expenses", "2026-05", None)]),
        ("Hello", []),
        # Unsure about the period or too broad: the model decides.
        ("Average spending over 6 months", []),
        ("How much did I spend in 2025?", []),
        ("Meera may have more absences", []),
        ("Expenses for 2026-13", []),
        ("Compare spending in October, November and December", []),
    ],
)
def test_plan(question, expected):
    assert plan(question) == expected


def test_followups_are_planned_only_when_they_stand_alone():
    assert plan("Which bills are unpaid?", followup=True) == [("unpaid", None, None)]
    assert plan("What did I spend this month?", followup=True)
    assert plan("And groceries?", followup=True) == []  # Which month?
    assert plan("Check the same bill again", followup=True) == []
    assert plan("Which of those had higher spending this month?", followup=True) == []


def test_direct_questions_are_exact():
    def read(question, **kwargs):
        found = direct_read(question, JANUARY, **kwargs)
        return found and found[0]

    assert read("How much did I spend last month?") == {
        "operation": "expenses",
        "period": "2026-12",
    }
    assert read("Which bills are unpaid?") == {"operation": "unpaid"}
    absent = {"operation": "staff", "period": "2027-01", "absences_more_than": 2}
    assert read("Who was absent more than twice this month?") == absent
    assert read("who was absent more than 2 days") == absent
    assert read("who was absent more than 2 days", followup=True) is None
    for other in [
        "How much did I spend on groceries this month?",
        "How much did I spend this month and why?",
        "Which bills are unpaid? Pay them.",
        "Who was absent more than twice this month without deduction?",
        "How much did I spend in may be too much",
    ]:
        assert read(other) is None


def test_rupees_use_indian_groups():
    values = ["0", "999", "1000", "123456.5", "12345678"]
    expected = ["₹0", "₹999", "₹1,000", "₹1,23,456.50", "₹1,23,45,678"]
    assert [rupees(Decimal(v)) for v in values] == expected


def test_localhost_database_does_not_wait_for_ipv6():
    url = "postgresql+psycopg://user:p%40ss@localhost:5433/db"
    resolved = Settings(database_url=SecretStr(url)).database_url.get_secret_value()
    assert resolved == url.replace("localhost", "127.0.0.1")
