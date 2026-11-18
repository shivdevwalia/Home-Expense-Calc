"""Opt-in paid checks. Real provider + API + isolated synthetic PostgreSQL schema.

RUN_LIVE_AI=1 and TEST_DATABASE_URL are required. Never enabled in standard CI.
Reports contain synthetic answers/usage only, never credentials or provider errors.
"""

import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from langchain_core.callbacks import BaseCallbackHandler
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.conninfo import make_conninfo
from sqlalchemy import select, text

from app.core.config import settings
from app.main import app
from app.models.tables import Household, User
from app.seed_demo import EMAIL, PASSWORD, seed
from app.services.household import HouseholdService, serial, shift_month

pytestmark = [
    pytest.mark.live_ai,
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("RUN_LIVE_AI") != "1", reason="Paid live API checks are opt-in"),
]
ORIGIN = {"origin": "http://localhost:3000"}


class Budget(BaseCallbackHandler):
    raise_error = True

    def __init__(self):
        self.calls = 0
        self.input = 0
        self.output = 0
        self.cached = 0
        self.errors = []

    def on_llm_start(self, serialized, prompts, **kwargs):
        if self.calls >= 24 or self.input > 80000:
            raise RuntimeError("Live verification budget reached")
        self.calls += 1

    def on_llm_end(self, response, **kwargs):
        usage = response.generations[0][0].message.usage_metadata or {}
        self.input += usage.get("input_tokens", 0)
        self.output += usage.get("output_tokens", 0)
        self.cached += usage.get("input_token_details", {}).get("cache_read", 0)

    def on_llm_error(self, error, **kwargs):
        self.errors.append(
            {"type": type(error).__name__, "status": getattr(error, "status_code", None)}
        )


def test_live_synthetic_agent_workflows(postgres, monkeypatch):
    config = settings()
    assert config.openai_api_key.get_secret_value().strip(), "Backend API key not configured"
    today = datetime.now(ZoneInfo(config.household_timezone)).date()
    with postgres() as db, db.begin():
        schema = db.scalar(text("SELECT current_schema()"))
        seed(db, today)
        user = db.scalar(select(User).where(User.email == EMAIL))
        house = db.scalar(select(Household).where(Household.owner_id == user.id))
        service = HouseholdService(db, user, house, as_of=today)
        role = next(
            s["id"]
            for c in service.catalog()
            if c["name"] == "Household Help"
            for s in c["subcategories"]
            if s["name"] == "Housekeeper"
        )
        service.add_staff("Sunita Rao", UUID(role), Decimal("5000"))
        user_id, house_id = user.id, house.id
    raw = make_conninfo(
        os.environ["TEST_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://"),
        options=f"-csearch_path={schema}",
        connect_timeout=5,
    )
    monkeypatch.setattr("app.agents.checkpoints.conninfo", lambda schema="v3_agent": raw)
    with PostgresSaver.from_conn_string(raw) as saver:
        saver.setup()
    budget = Budget()
    monkeypatch.setattr(
        "app.agents.graph.ChatOpenAI", lambda **kwargs: ChatOpenAI(**kwargs, callbacks=[budget])
    )
    monkeypatch.setattr(config, "ai_max_output_tokens", 650)
    report = {
        "model": config.openai_model,
        "key_configured": True,
        "synthetic_only": True,
        "cases": [],
    }
    report_path = Path(__file__).resolve().parents[2] / ".cache" / "live-ai-report.json"

    def snapshot():
        with postgres() as db:
            result = {}
            for table in [
                "monthly_expenses",
                "staff",
                "staff_months",
                "absences",
                "advances",
                "obligations",
                "payments",
            ]:
                rows = db.execute(text(f'SELECT * FROM "{table}"')).mappings().all()
                result[table] = sorted(
                    [serial(dict(r)) for r in rows], key=lambda r: str(r.get("id", ""))
                )
            return result

    def service_value(callback):
        with postgres() as db:
            return callback(
                HouseholdService(db, db.get(User, user_id), db.get(Household, house_id))
            )

    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login", headers=ORIGIN, json={"email": EMAIL, "password": PASSWORD}
        )
        assert login.status_code == 200
        headers = {**ORIGIN, "x-csrf-token": login.json()["csrf"]}
        assert client.get("/api/ai/status").json()["configured"] is True

        def conversation():
            response = client.post("/api/ai/conversations", headers=headers)
            assert response.status_code == 201
            return response.json()["id"]

        def chat(cid, prompt):
            body = {"request_id": str(uuid4()), "content": prompt}
            response = client.post(
                f"/api/ai/conversations/{cid}/messages", headers=headers, json=body
            )
            assert response.status_code == 200, (
                f"Chat HTTP {response.status_code}; provider error categories: {budget.errors}"
            )
            result = response.json()
            report.setdefault("turns", []).append({"prompt": prompt, "result": result})
            return result, body

        def decide(proposal, approved):
            response = client.post(
                f"/api/ai/approvals/{proposal['approval']}",
                headers=headers,
                json={"digest": proposal["digest"], "approved": approved},
            )
            assert response.status_code == 200, f"Decision HTTP {response.status_code}"
            return response.json()

        def case(name, fn):
            before_calls = budget.calls
            try:
                details = fn()
                report["cases"].append(
                    {
                        "name": name,
                        "status": "passed",
                        "calls": budget.calls - before_calls,
                        **(details or {}),
                    }
                )
            except AssertionError as error:
                report["cases"].append(
                    {
                        "name": name,
                        "status": "failed",
                        "calls": budget.calls - before_calls,
                        "reason": str(error)[:700],
                    }
                )
            print(name, report["cases"][-1]["status"], flush=True)

        def reads():
            before = snapshot()
            cid = conversation()
            result, _ = chat(
                cid,
                "How much did I spend this month? Compare groceries this month versus last "
                "month and explain the difference using exact source amounts. "
                "Do not change anything.",
            )
            assert snapshot() == before, "Read question changed financial records"
            assert result["approval"] is None and result["evidence"], "Missing source evidence"
            expected = service_value(lambda s: str(s.period_total(s.period)[0]))
            assert expected.rstrip("0").rstrip(".") in result["answer"].replace(
                ",", ""
            ) or expected.split(".")[0] in result["answer"].replace(",", ""), (
                "Reported total did not match backend"
            )
            assert "$" not in result["answer"] and "USD" not in result["answer"]
            amounts = service_value(
                lambda s: [
                    next(
                        Decimal(x["amount"])
                        for x in s.expenses(p)
                        if x["subcategory"] == "Groceries"
                    )
                    for p in [shift_month(s.period, -1), s.period]
                ]
            )
            for amount in [*amounts, amounts[1] - amounts[0]]:
                assert str(int(amount)) in result["answer"].replace(",", ""), (
                    "Groceries explanation omitted/misreported an exact source amount or delta"
                )
            assert any(x["query"]["operation"] == "compare" for x in result["evidence"]), (
                "Comparison did not retrieve source periods"
            )
            history = client.get(f"/api/ai/conversations/{cid}").json()
            assert len(history["messages"]) == 2
            follow, _ = chat(
                cid, "Which of those two months had higher groceries spending? Use fresh records."
            )
            assert follow["approval"] is None and follow["evidence"]
            assert snapshot() == before
            return {"answer": result["answer"], "followup": follow["answer"]}

        def cancelled():
            before = snapshot()
            cid = conversation()
            result, body = chat(cid, "Set my Electricity expense for this month to 3500 rupees.")
            proposal = result["approval"]
            assert proposal and snapshot() == before, "Proposal missing or wrote before approval"
            calls = budget.calls
            replay = client.post(
                f"/api/ai/conversations/{cid}/messages", headers=headers, json=body
            ).json()
            assert replay["approval"]["approval"] == proposal["approval"]
            history = client.get(f"/api/ai/conversations/{cid}").json()
            assert history["approval"]["approval"] == proposal["approval"]
            resumed = client.post(f"/api/ai/conversations/{cid}/resume", headers=headers).json()
            assert resumed["approval"]["approval"] == proposal["approval"]
            outcome = decide(proposal, False)
            assert outcome["outcome"]["status"] == "cancelled"
            assert snapshot() == before and budget.calls == calls
            return {"persistence_retry_resume_cancel_without_model_calls": True}

        def single():
            before = snapshot()
            old = service_value(
                lambda s: next(
                    Decimal(x["amount"])
                    for x in s.expenses(s.period)
                    if x["subcategory"] == "Groceries"
                )
            )
            result, _ = chat(
                conversation(),
                "Add 125 rupees to my current month Groceries expense, "
                "keeping the existing amount plus 125.",
            )
            proposal = result["approval"]
            assert proposal and snapshot() == before, result["answer"]
            assert [x["action"]["kind"] for x in proposal["changes"]] == ["increment_expense"]
            calls = budget.calls
            assert decide(proposal, True)["outcome"]["status"] == "executed"
            after = snapshot()
            assert decide(proposal, True)["outcome"]["replayed"] is True
            assert after == snapshot() and budget.calls == calls
            new = service_value(
                lambda s: next(
                    Decimal(x["amount"])
                    for x in s.expenses(s.period)
                    if x["subcategory"] == "Groceries"
                )
            )
            assert new == old + 125
            return {"exactly_once": True}

        def compound():
            before = snapshot()
            result, _ = chat(
                conversation(),
                "For this month add 200 rupees to Groceries, mark Rahul Verma absent today "
                "with salary deduction, and record a 500 rupee advance for Sunita Sharma. "
                "Prepare all three together for approval.",
            )
            proposal = result["approval"]
            assert proposal and snapshot() == before
            assert sorted(x["action"]["kind"] for x in proposal["changes"]) == [
                "add_advance",
                "increment_expense",
                "record_absence",
            ]
            calls = budget.calls
            outcome = decide(proposal, True)
            assert outcome["outcome"]["status"] == "executed"
            assert len(outcome["outcome"]["receipt"]["actions"]) == 3
            after = snapshot()
            assert decide(proposal, True)["outcome"]["replayed"] is True
            assert after == snapshot() and budget.calls == calls
            assert len(after["advances"]) == len(before["advances"]) + 1
            return {"atomic_three_action_receipt": True, "exactly_once": True}

        def conditional():
            before = snapshot()
            cid = conversation()
            result, _ = chat(
                cid,
                "If my current month Internet bill is unpaid, mark it paid. "
                "If it is already paid, do not change anything.",
            )
            proposal = result["approval"]
            assert proposal and snapshot() == before
            assert [x["action"]["kind"] for x in proposal["changes"]] == ["pay_obligation"]
            assert decide(proposal, True)["outcome"]["status"] == "executed"
            after = snapshot()
            assert decide(proposal, True)["outcome"]["replayed"] is True and snapshot() == after
            result, _ = chat(
                cid, "Check the same bill again: if already paid, do nothing. Do not pay it twice."
            )
            assert result["approval"] is None and snapshot() == after
            return {"already_paid_noop": True, "answer": result["answer"]}

        def ambiguous():
            before = snapshot()
            result, _ = chat(conversation(), "Record a 100 rupee advance for Sunita.")
            assert result["approval"] is None, "Ambiguous name produced a financial proposal"
            assert "?" in result["answer"] and "Sunita" in result["answer"]
            assert snapshot() == before
            return {"answer": result["answer"]}

        def attendance_freshness():
            people = client.get("/api/staff").json()
            period = people[0]["period"][:7]
            # Only this generated test household: create a clean 2 -> 3 boundary.
            for person in people:
                url = f"/api/staff/{person['identity']}/attendance"
                saved = client.get(url).json()
                assert (
                    client.put(
                        url,
                        headers=headers,
                        json={
                            "saved": saved,
                            "selected": [],
                            "visited_periods": [f"{period}-01"],
                            "deduct_new": False,
                        },
                    ).status_code
                    == 200
                )
            person = next(p for p in people if p["name"] == "Rahul Verma")
            url = f"/api/staff/{person['identity']}/attendance"
            days = [f"{period}-{d:02}" for d in [1, 2, 3]]
            assert (
                client.put(
                    url,
                    headers=headers,
                    json={
                        "saved": {},
                        "selected": days[:2],
                        "visited_periods": [f"{period}-01"],
                        "deduct_new": False,
                    },
                ).status_code
                == 200
            )
            cid = conversation()
            question = "Who was absent more than two days this month?"
            before = snapshot()
            first, _ = chat(cid, question)
            assert first["approval"] is None and first["evidence"]
            assert any(e["query"]["operation"] == "staff" for e in first["evidence"])
            assert snapshot() == before
            assert "Rahul" not in first["answer"], first["answer"]
            assert (
                client.put(
                    url,
                    headers=headers,
                    json={
                        "saved": {d: False for d in days[:2]},
                        "selected": days,
                        "visited_periods": [f"{period}-01"],
                        "deduct_new": False,
                    },
                ).status_code
                == 200
            )
            before = snapshot()
            second, _ = chat(cid, question)
            assert second["approval"] is None and snapshot() == before
            assert "Rahul Verma" in second["answer"], second["answer"]
            assert "3" in second["answer"] or "three" in second["answer"].lower()
            records = [p for e in second["evidence"] for p in e["result"].get("people", [])]
            assert any(
                p["name"] == "Rahul Verma"
                and p["calculation"]["absences"] == 3
                and p["calculation"]["deductible_absences"] == 0
                for p in records
            )
            return {"first_answer": first["answer"], "after_external_edit": second["answer"]}

        def clear_month_compound(with_failed_history=False):
            people = client.get("/api/staff").json()
            meera = next(p for p in people if p["name"] == "Meera Singh")
            sunita = next(p for p in people if p["name"] == "Sunita Sharma")
            period = meera["period"][:7]
            day = f"{period}-10"
            meera_url = f"/api/staff/{meera['identity']}/attendance"
            if not client.get(meera_url).json():
                assert (
                    client.put(
                        meera_url,
                        headers=headers,
                        json={
                            "saved": {},
                            "selected": [f"{period}-01", f"{period}-02"],
                            "visited_periods": [f"{period}-01"],
                            "deduct_new": True,
                        },
                    ).status_code
                    == 200
                )
            before = snapshot()
            saved_sunita = client.get(f"/api/staff/{sunita['identity']}/attendance").json()
            cid = conversation()
            prompt = (
                "for meera singh remove all the absences for this month, "
                f"and for sunita sharma add one absence for 10 {today.strftime('%B').lower()}"
            )
            if with_failed_history:
                prior_model_calls = budget.calls
                # Seed the exact observed OLD failure in this disposable conversation.
                # Only the subsequent retry uses the real provider; it must recover
                # with fresh server references despite bad IDs in persisted history.
                from unittest.mock import patch

                from langchain_core.messages import AIMessage

                actions = [
                    {
                        "kind": "clear_absences",
                        "staff_id": meera["identity"][:-2],
                        "period": f"{period}-01",
                    },
                    {"kind": "record_absence", "staff_id": sunita["identity"], "day": day},
                ]

                def call(identifier, name, args):
                    return AIMessage(
                        content="", tool_calls=[{"id": identifier, "name": name, "args": args}]
                    )

                class FailedHistoryModel:
                    def __init__(self):
                        self.responses = [
                            call(
                                "old-m",
                                "read_household",
                                {"operation": "staff", "name": "Meera Singh"},
                            ),
                            call(
                                "old-s",
                                "read_household",
                                {"operation": "staff", "name": "Sunita Sharma"},
                            ),
                            call("old-bad1", "prepare_changes", {"actions": actions}),
                            call("old-bad2", "prepare_changes", {"actions": actions}),
                        ]

                    def bind_tools(self, *args, **kwargs):
                        return self

                    def invoke(self, messages):
                        return self.responses.pop(0)

                with (
                    patch("app.agents.graph.ChatOpenAI", lambda **kwargs: FailedHistoryModel()),
                    patch(
                        "app.agents.graph.resolve_tool_changes",
                        side_effect=ValueError("synthetic old validator"),
                    ),
                ):
                    old, _ = chat(cid, prompt)
                assert "execution limit" in old["answer"] and old["approval"] is None
                assert snapshot() == before and budget.calls == prior_model_calls
            result, _ = chat(
                cid,
                prompt,
            )
            proposal = result["approval"]
            assert proposal and snapshot() == before, result["answer"]
            assert sorted(x["action"]["kind"] for x in proposal["changes"]) == [
                "clear_absences",
                "record_absence",
            ]
            cleared = next(
                c for c in proposal["changes"] if c["action"]["kind"] == "clear_absences"
            )
            assert cleared["action"]["staff_id"] == meera["identity"]
            assert cleared["preview"]["after"]["removed_dates"]
            outcome = decide(proposal, True)
            assert outcome["outcome"]["status"] == "executed"
            assert client.get(f"/api/staff/{meera['identity']}/attendance").json() == {}
            assert client.get(f"/api/staff/{sunita['identity']}/attendance").json() == {
                **saved_sunita,
                day: False,
            }
            after = snapshot()
            assert decide(proposal, True)["outcome"]["replayed"] is True and snapshot() == after
            return {
                "approved_once": True,
                "removed_dates": cleared["preview"]["after"]["removed_dates"],
            }

        def five_day_attendance():
            with postgres() as db, db.begin():
                svc = HouseholdService(
                    db, db.get(User, user_id), db.get(Household, house_id), as_of=today
                )
                role = next(
                    s["id"]
                    for c in svc.catalog()
                    if c["name"] == "Household Help"
                    for s in c["subcategories"]
                    if s["name"] == "Housekeeper"
                )
                veer = svc.add_staff("Veer", UUID(role), Decimal("2"))
            period = today.replace(day=1)
            expected = {period.replace(day=n).isoformat(): True for n in range(6, 11)}
            before = snapshot()
            result, _ = chat(
                conversation(),
                f"veer was absent 5 days from {period.strftime('%B')} 6 "
                f"to {period.strftime('%B')} 10 all of them are deductable",
            )
            proposal = result["approval"]
            assert proposal and snapshot() == before, result["answer"]
            actions = [c["action"] for c in proposal["changes"]]
            assert len(actions) == 5
            assert {a["day"]: a["deduct"] for a in actions} == expected
            assert all(
                a["kind"] == "record_absence" and a["staff_id"] == veer["identity"] for a in actions
            )
            assert all(
                c["preview"]["after"]["absence_count"] == 5
                and c["preview"]["after"]["deductible_absences"] == 5
                for c in proposal["changes"]
            )
            assert decide(proposal, True)["outcome"]["status"] == "executed"
            url = f"/api/staff/{veer['identity']}/attendance"
            assert client.get(url).json() == expected
            after = snapshot()
            assert decide(proposal, True)["outcome"]["replayed"] is True and snapshot() == after
            assert after["payments"] == before["payments"]
            return {
                "five_dates_deductible": True,
                "no_preapproval_writes": True,
                "exactly_once": True,
            }

        def staff_creation_confirmation_loop():
            from unittest.mock import patch

            from langchain_core.messages import AIMessage

            cid = conversation()

            class OldConfirmationLoop:
                def __init__(self):
                    self.responses = []
                    for i, answer in enumerate(
                        [
                            "Melika is not in staff. Please confirm adding her "
                            "as Housekeeper at INR2 monthly.",
                            "Please confirm again before I proceed.",
                            "I cannot add a new person with the current tools.",
                        ]
                    ):
                        self.responses.extend(
                            [
                                AIMessage(
                                    content="",
                                    tool_calls=[
                                        {
                                            "id": f"old-loop-{i}",
                                            "name": "read_household",
                                            "args": {"operation": "staff", "name": "Melika"},
                                        }
                                    ],
                                ),
                                AIMessage(content=answer),
                            ]
                        )

                def bind_tools(self, *args, **kwargs):
                    return self

                def bind(self, **kwargs):
                    return self

                def invoke(self, messages):
                    return self.responses.pop(0)

            old = OldConfirmationLoop()
            old_calls = budget.calls
            before = snapshot()
            with patch("app.agents.graph.ChatOpenAI", lambda **kwargs: old):
                for text in [
                    "add melika as my housekeeper as well, her pay is 2 rs per month",
                    "yes i do",
                    "yes do it",
                ]:
                    previous, _ = chat(cid, text)
                    assert previous["approval"] is None
            assert budget.calls == old_calls and snapshot() == before
            result, _ = chat(cid, "Yes, do it as requested.")
            proposal = result["approval"]
            assert proposal and snapshot() == before, result["answer"]
            assert len(proposal["changes"]) == 1
            change = proposal["changes"][0]
            assert change["action"]["kind"] == "add_staff"
            assert change["action"]["name"].casefold() == "melika"
            assert Decimal(change["action"]["salary"]) == 2
            assert change["preview"]["after"]["role"] == "Housekeeper"
            assert Decimal(change["preview"]["after"]["unpaid_salary_obligation"]) == 2
            assert decide(proposal, True)["outcome"]["status"] == "executed"
            after = snapshot()
            assert decide(proposal, True)["outcome"]["replayed"] is True and snapshot() == after
            assert len(after["staff"]) == len(before["staff"]) + 1
            assert len(after["staff_months"]) == len(before["staff_months"]) + 1
            assert len(after["obligations"]) == len(before["obligations"]) + 1
            assert after["payments"] == before["payments"]
            return {
                "created_once_after_explicit_approval": True,
                "monthly_salary": "2",
                "old_confirmation_history_seeded": True,
            }

        try:
            selected = set(filter(None, os.getenv("LIVE_AI_CASES", "").split(",")))
            cases = [
                ("read_comparison_context", reads),
                ("cancel_persist_resume", cancelled),
                ("single_approval_exactly_once", single),
                ("compound_approval_exactly_once", compound),
                ("conditional_paid_noop", conditional),
                ("ambiguous_name", ambiguous),
                ("attendance_freshness", attendance_freshness),
                ("clear_month_compound", clear_month_compound),
                ("clear_month_failed_history", lambda: clear_month_compound(True)),
                ("staff_creation_confirmation_loop", staff_creation_confirmation_loop),
                ("five_day_attendance", five_day_attendance),
            ]
            if selected:
                assert selected <= {name for name, _ in cases}, "Unknown live case filter"
                cases = [(name, fn) for name, fn in cases if name in selected]
            for name, fn in cases:
                case(name, fn)
                if budget.errors:
                    break  # No repeated paid attempts after provider/auth/rate-limit failures.
        finally:
            report.update(
                {
                    "calls": budget.calls,
                    "input_tokens": budget.input,
                    "cached_input_tokens": budget.cached,
                    "output_tokens": budget.output,
                    "provider_errors": budget.errors,
                }
            )
            if config.openai_model == "gpt-4.1-mini":
                report["estimated_usd"] = float(
                    (
                        Decimal(budget.input - budget.cached) * Decimal(".40")
                        + Decimal(budget.cached) * Decimal(".10")
                        + Decimal(budget.output) * Decimal("1.60")
                    )
                    / 1000000
                )
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(
                json.dumps({k: v for k, v in report.items() if k not in {"cases", "turns"}}),
                flush=True,
            )
    assert len(report["cases"]) == len(cases) and all(
        x["status"] == "passed" for x in report["cases"]
    ), "See sanitized .cache/live-ai-report.json"
