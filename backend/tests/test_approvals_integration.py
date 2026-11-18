from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents.actions import ChangeSet
from app.agents.approvals import ApprovalService
from app.main import app
from app.models.tables import ActionReceipt, Conversation, Expense, Household, User
from app.services.household import HouseholdService

pytestmark = pytest.mark.integration
ORIGIN = {"origin": "http://localhost:3000"}


@pytest.mark.parametrize("mode", ["execute", "cancel", "stale", "invalid_role"])
def test_add_staff_preview_and_approval_are_scoped_atomic_and_idempotent(postgres, mode):
    from decimal import Decimal

    from app.models.tables import Obligation, Payment, Staff, StaffMonth

    with TestClient(app) as client:
        actor, conversation, _ = setup(client, postgres)
        with postgres() as db:
            approval = services(db, actor)
            change = ChangeSet.model_validate(
                {
                    "actions": [
                        {
                            "kind": "add_staff",
                            "name": " Melika ",
                            "role": "Unknown" if mode == "invalid_role" else "Housekeeper",
                            "salary": "2",
                        }
                    ]
                }
            )
            if mode == "invalid_role":
                with pytest.raises(HTTPException) as error:
                    approval.prepare(conversation, change)
                assert error.value.status_code == 422
                assert db.scalar(select(Staff)) is None
                return
            preview = approval.prepare(conversation, change)
            db.commit()
            after = preview["changes"][0]["preview"]["after"]
            assert after["name"] == "Melika" and after["role"] == "Housekeeper"
            assert Decimal(after["base_salary"]) == 2
            assert Decimal(after["unpaid_salary_obligation"]) == 2
            assert db.scalar(select(Staff)) is None
            assert db.scalar(select(Obligation)) is None
            if mode == "stale":
                role = preview["changes"][0]["preview"]["before"]["role_id"]
                approval.s.add_staff("mELIKA", UUID(role), Decimal("2"))
                db.commit()
            result = approval.execute(
                UUID(preview["approval"]), preview["digest"], mode != "cancel"
            )
            assert (
                result["status"]
                == {"execute": "executed", "cancel": "cancelled", "stale": "stale"}[mode]
            )
            if mode == "execute":
                assert approval.execute(UUID(preview["approval"]), preview["digest"], True)[
                    "replayed"
                ]
                assert len(db.scalars(select(Staff)).all()) == 1
                assert len(db.scalars(select(StaffMonth)).all()) == 1
                assert len(db.scalars(select(Obligation)).all()) == 1
                assert db.scalar(select(StaffMonth)).salary == 2
                assert db.scalar(select(Obligation)).paid_at is None
                assert db.scalar(select(Payment)) is None
            elif mode == "cancel":
                assert db.scalar(select(Staff)) is None
                assert db.scalar(select(Obligation)) is None


def test_add_staff_batch_failure_rolls_back_person_salary_and_obligation(postgres, monkeypatch):
    with TestClient(app) as client:
        actor, conversation, sub = setup(client, postgres)
        with postgres() as db:
            approval = services(db, actor)
            from app.models.tables import Obligation, Staff, StaffMonth

            preview = approval.prepare(
                conversation,
                ChangeSet.model_validate(
                    {
                        "actions": [
                            {
                                "kind": "add_staff",
                                "name": "Melika",
                                "role": "Housekeeper",
                                "salary": "2",
                            },
                            {"kind": "set_expense", "subcategory_id": sub, "amount": "100"},
                        ]
                    }
                ),
            )
            db.commit()

            def fail(*args, **kwargs):
                raise HTTPException(422, "Synthetic failure")

            monkeypatch.setattr(approval.s, "set_expense", fail)
            with pytest.raises(HTTPException):
                approval.execute(UUID(preview["approval"]), preview["digest"], True)
            db.rollback()
            for model in [Staff, StaffMonth, Obligation, ActionReceipt]:
                assert db.scalar(select(model)) is None


@pytest.mark.parametrize("decision", ["execute", "cancel", "stale", "failure"])
def test_clear_month_and_record_other_person_is_exact_atomic_and_scoped(
    postgres, monkeypatch, decision
):
    from datetime import timedelta
    from decimal import Decimal

    from app.schemas.household import AttendanceInput

    with TestClient(app) as client:
        actor, conversation, _ = setup(client, postgres)
        with postgres() as db:
            approval = services(db, actor)
            service = approval.s
            role = next(
                s["id"]
                for c in service.catalog()
                if c["name"] == "Household Help"
                for s in c["subcategories"]
                if s["name"] == "Cook"
            )
            meera = UUID(service.add_staff("Meera Singh", UUID(role), Decimal("8500"))["identity"])
            sunita = UUID(
                service.add_staff("Sunita Sharma", UUID(role), Decimal("9000"))["identity"]
            )
            period = service.period
            prior = period - timedelta(days=1)
            days = [period.replace(day=1), period.replace(day=2)]
            service.set_attendance(
                meera,
                AttendanceInput(saved={}, selected=days, visited_periods=[period], deduct_new=True),
            )
            service.set_attendance(
                meera,
                AttendanceInput(
                    saved={},
                    selected=[prior],
                    visited_periods=[prior.replace(day=1)],
                    deduct_new=False,
                ),
            )
            service.save_advance(meera, Decimal("1000"), "Synthetic")
            db.commit()
            changes = ChangeSet.model_validate(
                {
                    "actions": [
                        {
                            "kind": "clear_absences",
                            "staff_id": str(meera),
                            "period": period.isoformat(),
                        },
                        {
                            "kind": "record_absence",
                            "staff_id": str(sunita),
                            "day": period.replace(day=10).isoformat(),
                            "deduct": False,
                        },
                    ]
                }
            )
            proposal = approval.prepare(conversation, changes)
            db.commit()
            assert proposal["changes"][0]["preview"]["after"]["removed_dates"] == [
                d.isoformat() for d in days
            ]
            assert proposal["changes"][0]["preview"]["before"]["absence_count"] == 2
            assert proposal["changes"][0]["preview"]["before"]["deductible_absences"] == 2
            assert (
                Decimal(proposal["changes"][0]["preview"]["before"]["remaining_salary"])
                == service.salary(meera, period).remaining
            )
            assert proposal["changes"][1]["preview"]["before"]["absence_count"] == 0
            assert proposal["changes"][1]["preview"]["after"]["absence_count"] == 1
            assert Decimal(proposal["changes"][0]["preview"]["after"]["remaining_salary"]) == 7500
            assert len(service.attendance(meera, {period})) == 2  # Preview did not delete.
            assert service.attendance(sunita, {period}) == {}
            if decision == "stale":
                service.set_attendance(
                    meera,
                    AttendanceInput(
                        saved={d: True for d in days},
                        selected=[*days, period.replace(day=3)],
                        visited_periods=[period],
                    ),
                )
                db.commit()
            if decision == "failure":
                original = service.set_attendance

                def fail_second(identity, body):
                    if identity == sunita:
                        raise HTTPException(422, "Synthetic second-operation failure")
                    return original(identity, body)

                monkeypatch.setattr(service, "set_attendance", fail_second)
                with pytest.raises(HTTPException):
                    approval.execute(UUID(proposal["approval"]), proposal["digest"], True)
                db.rollback()
                assert len(service.attendance(meera, {period})) == 2
                assert service.attendance(sunita, {period}) == {}
            else:
                result = approval.execute(
                    UUID(proposal["approval"]), proposal["digest"], decision != "cancel"
                )
                assert (
                    result["status"]
                    == {"execute": "executed", "cancel": "cancelled", "stale": "stale"}[decision]
                )
                if decision == "execute":
                    assert service.attendance(meera, {period}) == {}
                    assert service.attendance(sunita, {period}) == {
                        period.replace(day=10).isoformat(): False
                    }
                    assert len(result["receipt"]["actions"]) == 2
                    assert approval.execute(UUID(proposal["approval"]), proposal["digest"], True)[
                        "replayed"
                    ]
                else:
                    assert len(service.attendance(meera, {period})) == (
                        3 if decision == "stale" else 2
                    )
                    assert service.attendance(sunita, {period}) == {}
            assert service.attendance(meera, {prior.replace(day=1)}) == {prior.isoformat(): False}


def setup(client, factory, email="approval@example.com"):
    result = client.post(
        "/api/auth/signup",
        headers=ORIGIN,
        json={"email": email, "password": "approval-test-password"},
    )
    assert result.status_code == 201
    user_id = UUID(result.json()["user"]["id"])
    sub = next(
        s["id"]
        for c in client.get("/api/catalog").json()
        if c["name"] == "Food & Groceries"
        for s in c["subcategories"]
        if s["name"] == "Groceries"
    )
    with factory() as db:
        house = db.scalar(select(Household).where(Household.owner_id == user_id))
        conversation = Conversation(household_id=house.id)
        db.add(conversation)
        db.commit()
        return user_id, conversation.id, sub


def services(db, user_id):
    user = db.get(User, user_id)
    house = db.scalar(select(Household).where(Household.owner_id == user_id))
    return ApprovalService(HouseholdService(db, user, house))


def test_exact_approval_and_replay_prevent_duplicate_increment(postgres):
    with TestClient(app) as client:
        actor, conversation, sub = setup(client, postgres)
        with postgres() as db:
            service = services(db, actor)
            proposal = service.prepare(
                conversation,
                ChangeSet.model_validate(
                    {
                        "actions": [
                            {"kind": "increment_expense", "subcategory_id": sub, "amount": "2000"}
                        ]
                    }
                ),
            )
            db.commit()
            assert db.scalar(select(Expense)) is None
            with pytest.raises(HTTPException) as error:
                service.execute(UUID(proposal["approval"]), "0" * 64, True)
            assert error.value.status_code == 403
            db.rollback()
            result = service.execute(UUID(proposal["approval"]), proposal["digest"], True)
            assert result["status"] == "executed"
            replay = service.execute(UUID(proposal["approval"]), proposal["digest"], True)
            assert replay["replayed"] is True
            assert db.scalar(select(Expense)).amount == 2000
            assert len(db.scalars(select(ActionReceipt)).all()) == 1


def test_cancel_and_stale_proposals_make_no_financial_changes(postgres):
    with TestClient(app) as client:
        actor, conversation, sub = setup(client, postgres)
        changes = ChangeSet.model_validate(
            {"actions": [{"kind": "set_expense", "subcategory_id": sub, "amount": "500"}]}
        )
        with postgres() as db:
            service = services(db, actor)
            cancelled = service.prepare(conversation, changes)
            db.commit()
            assert (
                service.execute(UUID(cancelled["approval"]), cancelled["digest"], False)["status"]
                == "cancelled"
            )
            assert db.scalar(select(Expense)) is None
            stale = service.prepare(conversation, changes)
            db.commit()
            service.s.set_expense(UUID(sub), 100)
            db.commit()
            result = service.execute(UUID(stale["approval"]), stale["digest"], True)
            assert result["status"] == "stale"
            assert db.scalar(select(Expense)).amount == 100


def test_foreign_approval_and_unknown_action_are_rejected(postgres):
    from pydantic import ValidationError

    with TestClient(app) as first, TestClient(app) as second:
        actor, conversation, sub = setup(first, postgres)
        other, _, _ = setup(second, postgres, "other@example.com")
        with postgres() as db:
            proposal = services(db, actor).prepare(
                conversation,
                ChangeSet.model_validate(
                    {"actions": [{"kind": "set_expense", "subcategory_id": sub, "amount": "500"}]}
                ),
            )
            db.commit()
            with pytest.raises(HTTPException) as error:
                services(db, other).execute(UUID(proposal["approval"]), proposal["digest"], True)
            assert error.value.status_code == 404
        with pytest.raises(ValidationError):
            ChangeSet.model_validate(
                {"actions": [{"kind": "execute_sql", "query": "DELETE FROM users"}]}
            )


def compound_setup(client, postgres):
    from app.services.finance import money

    actor, conversation, sub = setup(client, postgres)
    role = next(
        s["id"]
        for c in client.get("/api/catalog").json()
        if c["name"] == "Household Help"
        for s in c["subcategories"]
        if s["name"] == "Cook"
    )
    db = postgres()
    approval = services(db, actor)
    person = approval.s.add_staff("Sunita", UUID(role), money("9000"))
    db.commit()
    change_set = ChangeSet.model_validate(
        {
            "actions": [
                {"kind": "increment_expense", "subcategory_id": sub, "amount": "2000"},
                {
                    "kind": "record_absence",
                    "staff_id": person["identity"],
                    "day": approval.s.today.isoformat(),
                    "deduct": True,
                },
                {
                    "kind": "add_advance",
                    "staff_id": person["identity"],
                    "amount": "500",
                    "note": "Travel",
                },
            ]
        }
    )
    return db, approval, actor, conversation, person, change_set


def test_compound_preview_matches_final_net_salary_and_atomic_actions(postgres):
    from app.services.finance import calculate_salary, money

    with TestClient(app) as client:
        db, service, _, conversation, person, changes = compound_setup(client, postgres)
        try:
            proposal = service.prepare(conversation, changes)
            db.commit()
            expected = calculate_salary(
                money("9000"), service.s.period, [True], [money("500")]
            ).remaining
            for change in proposal["changes"][1:]:
                assert change["preview"]["after"]["remaining_salary"] == str(expected)
            result = service.execute(UUID(proposal["approval"]), proposal["digest"], True)
            assert len(result["receipt"]["actions"]) == 3
            assert (
                service.s.salary(UUID(person["identity"]), service.s.period).remaining == expected
            )
        finally:
            db.close()


def test_compound_failure_rolls_back_every_financial_write(postgres, monkeypatch):
    from app.models.tables import Absence, Approval

    with TestClient(app) as client:
        db, service, _, conversation, _, changes = compound_setup(client, postgres)
        try:
            proposal = service.prepare(conversation, changes)
            db.commit()

            def fail(*args, **kwargs):
                raise HTTPException(422, "Simulated operation failure")

            monkeypatch.setattr(service.s, "save_advance", fail)
            with pytest.raises(HTTPException):
                service.execute(UUID(proposal["approval"]), proposal["digest"], True)
            db.rollback()
            assert db.scalar(select(Expense)) is None
            assert db.scalar(select(Absence)) is None
            assert db.get(Approval, UUID(proposal["approval"])).status == "pending"
            assert db.scalar(select(ActionReceipt)) is None
        finally:
            db.close()


def test_concurrent_approval_retries_write_once(postgres):
    from concurrent.futures import ThreadPoolExecutor

    with TestClient(app) as client:
        actor, conversation, sub = setup(client, postgres)
        with postgres() as db:
            proposal = services(db, actor).prepare(
                conversation,
                ChangeSet.model_validate(
                    {
                        "actions": [
                            {"kind": "increment_expense", "subcategory_id": sub, "amount": "2000"}
                        ]
                    }
                ),
            )
            db.commit()

        def run():
            with postgres() as db:
                return services(db, actor).execute(
                    UUID(proposal["approval"]), proposal["digest"], True
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: run(), range(2)))
        assert sorted(x["replayed"] for x in results) == [False, True]
        with postgres() as db:
            assert db.scalar(select(Expense)).amount == 2000
            assert len(db.scalars(select(ActionReceipt)).all()) == 1


@pytest.mark.parametrize("changed_after_preview", [False, True])
def test_older_preview_keeps_original_digest_and_revalidation(postgres, changed_after_preview):
    from app.agents.approvals import fingerprint
    from app.models.tables import Approval
    from app.services.finance import money

    with TestClient(app) as client:
        db, service, _, conversation, person, changes = compound_setup(client, postgres)
        try:
            proposal = service.prepare(conversation, changes)
            record = db.get(Approval, UUID(proposal["approval"]))
            # A pre-upgrade pending record, without the new display comparison fields.
            legacy = {"changes": service.preview(changes, include_comparison=False)}
            record.action_set, record.digest = legacy, fingerprint(legacy)
            old_digest = record.digest
            db.commit()
            rendered = service.present(record)
            attendance = next(
                c for c in rendered["changes"] if c["action"]["kind"] == "record_absence"
            )
            assert attendance["preview"]["before"]["absence_count"] == 0
            assert attendance["preview"]["after"]["absence_count"] == 1
            assert money(attendance["preview"]["before"]["remaining_salary"]) == 9000
            assert fingerprint(record.action_set) == old_digest
            assert "remaining_salary" not in record.action_set["changes"][1]["preview"]["before"]
            if changed_after_preview:
                service.s.save_advance(UUID(person["identity"]), money("25"), "External edit")
                db.commit()
            result = service.execute(record.id, old_digest, True)
            assert result["status"] == ("stale" if changed_after_preview else "executed")
            if changed_after_preview:
                assert db.scalar(select(Expense)) is None
            else:
                assert len(result["receipt"]["actions"]) == 3
        finally:
            db.close()


@pytest.mark.parametrize("mode", ["execute", "cancel", "stale", "failure"])
def test_five_distinct_attendance_days_are_atomic(postgres, monkeypatch, mode):
    from app.schemas.household import AttendanceInput

    with TestClient(app) as client:
        db, approval, _, conversation, person, _ = compound_setup(client, postgres)
        try:
            identity = UUID(person["identity"])
            period = approval.s.period
            existing = period.replace(day=2)
            approval.s.set_attendance(
                identity,
                AttendanceInput(
                    saved={}, selected=[existing], visited_periods=[period], deduct_new=False
                ),
            )
            db.commit()
            before = {existing.isoformat(): False}
            days = [period.replace(day=n) for n in range(6, 11)]
            changes = ChangeSet.model_validate(
                {
                    "actions": [
                        {
                            "kind": "record_absence",
                            "staff_id": str(identity),
                            "day": d.isoformat(),
                            "deduct": True,
                        }
                        for d in days
                    ]
                }
            )
            proposal = approval.prepare(conversation, changes)
            db.commit()
            assert approval.s.attendance(identity, {period}) == before
            for item in proposal["changes"]:
                assert item["preview"]["after"]["absence_count"] == 6
                assert item["preview"]["after"]["deductible_absences"] == 5
            if mode == "stale":
                approval.s.set_attendance(
                    identity,
                    AttendanceInput(
                        saved=before,
                        selected=[existing, period.replace(day=3)],
                        visited_periods=[period],
                    ),
                )
                db.commit()
            if mode == "failure":
                original = approval.s.set_attendance
                count = 0

                def fail_third(*args, **kwargs):
                    nonlocal count
                    count += 1
                    if count == 3:
                        raise HTTPException(422, "Synthetic third-day failure")
                    return original(*args, **kwargs)

                monkeypatch.setattr(approval.s, "set_attendance", fail_third)
                with pytest.raises(HTTPException):
                    approval.execute(UUID(proposal["approval"]), proposal["digest"], True)
                db.rollback()
                assert approval.s.attendance(identity, {period}) == before
            else:
                result = approval.execute(
                    UUID(proposal["approval"]), proposal["digest"], mode != "cancel"
                )
                assert (
                    result["status"]
                    == {"execute": "executed", "cancel": "cancelled", "stale": "stale"}[mode]
                )
                if mode == "execute":
                    expected = {**before, **{d.isoformat(): True for d in days}}
                    assert approval.s.attendance(identity, {period}) == expected
                    assert approval.execute(UUID(proposal["approval"]), proposal["digest"], True)[
                        "replayed"
                    ]
                    assert approval.s.attendance(identity, {period}) == expected
                elif mode == "cancel":
                    assert approval.s.attendance(identity, {period}) == before
        finally:
            db.close()


@pytest.mark.parametrize("variant", ["duplicate", "opposite", "clear_first", "clear_last"])
def test_overlapping_attendance_actions_remain_rejected(postgres, variant):
    with TestClient(app) as client:
        db, approval, _, conversation, person, _ = compound_setup(client, postgres)
        try:
            single = {
                "kind": "record_absence",
                "staff_id": person["identity"],
                "day": approval.s.today.isoformat(),
                "deduct": True,
            }
            other = dict(single)
            if variant == "opposite":
                other = {k: v for k, v in single.items() if k != "deduct"}
                other["kind"] = "remove_absence"
            elif variant.startswith("clear"):
                other = {
                    "kind": "clear_absences",
                    "staff_id": person["identity"],
                    "period": approval.s.period.isoformat(),
                }
            actions = [other, single] if variant == "clear_first" else [single, other]
            with pytest.raises(HTTPException) as error:
                approval.prepare(conversation, ChangeSet.model_validate({"actions": actions}))
            assert error.value.status_code == 422
        finally:
            db.close()
