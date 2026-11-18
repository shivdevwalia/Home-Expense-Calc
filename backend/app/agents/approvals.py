import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select

from app.agents.actions import ChangeSet
from app.models.tables import (
    Absence,
    ActionReceipt,
    Advance,
    Approval,
    Conversation,
    Expense,
    Obligation,
    Staff,
    StaffMonth,
    Subcategory,
)
from app.schemas.household import AttendanceInput
from app.services.finance import calculate_salary, money
from app.services.household import HouseholdService, serial, shift_month


def canonical(value) -> str:
    return json.dumps(serial(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fingerprint(value) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class ApprovalService:
    def __init__(self, service: HouseholdService):
        self.s, self.db = service, service.db

    def preview(self, changes: ChangeSet, *, include_comparison=True):
        output, targets = [], set()
        for action in changes.actions:
            args = action.model_dump(mode="json")
            kind = action.kind
            if kind == "add_staff":
                roles = [
                    r
                    for c in self.s.catalog()
                    if c["name"] == "Household Help"
                    for r in c["subcategories"]
                    if r["name"].casefold() == action.role.casefold()
                ]
                if len(roles) != 1:
                    raise HTTPException(
                        422, "Choose an available staff role from a staff/catalog read"
                    )
                from uuid import UUID

                name, role, salary, staff, month = self.s.staff_creation_context(
                    action.name, UUID(roles[0]["id"]), action.salary
                )
                saved = self.s.attendance(staff.id, {self.s.period}) if staff else {}
                advances = (
                    list(
                        self.db.scalars(
                            select(Advance.amount).where(
                                Advance.household_id == self.s.scope, Advance.staff_id == staff.id
                            )
                        )
                    )
                    if staff
                    else []
                )
                net = calculate_salary(salary, self.s.period, list(saved.values()), advances)
                preview = {
                    "label": name,
                    "period": self.s.period,
                    "before": {
                        "active": False,
                        "role_id": role.id,
                        "identity": staff.id if staff else None,
                        "month_id": month.id if month else None,
                        "month_version": month.version if month else None,
                        "attendance_fingerprint": fingerprint(saved),
                        "advance_fingerprint": fingerprint(advances),
                    },
                    "after": {
                        "name": name,
                        "role": role.name,
                        "base_salary": salary,
                        "remaining_salary": net.remaining,
                        "unpaid_salary_obligation": salary,
                        "total_advance_deductions": net.advances,
                        "absence_count": net.absences,
                        "reuses_history": staff is not None,
                    },
                    "warning": "Creates this month's salary record and an unpaid obligation. "
                    "No payment is sent and no automatic monthly rollover is added.",
                }
                key = f"new_staff:{role.id}:{name.casefold()}:{self.s.period}"
            elif kind in {"set_expense", "increment_expense"}:
                sub = self.s.get(Subcategory, action.subcategory_id)
                from app.models.tables import Category

                if self.s.get(Category, sub.category_id).name == "Household Help":
                    raise HTTPException(422, "Use a salary action for household help")
                record = self.db.scalar(
                    select(Expense).where(
                        Expense.household_id == self.s.scope,
                        Expense.subcategory_id == sub.id,
                        Expense.period == self.s.period,
                    )
                )
                before = {
                    "id": record.id if record else None,
                    "amount": record.amount if record else Decimal("0.00"),
                    "version": record.version if record else None,
                }
                after = money(
                    action.amount + before["amount"]
                    if kind == "increment_expense"
                    else action.amount
                )
                preview = {
                    "label": sub.name,
                    "period": self.s.period,
                    "before": before,
                    "after": {"amount": after},
                    "warning": "Existing payment obligations keep their original amounts.",
                }
                key = f"expense:{sub.id}:{self.s.period}"
            elif kind in {"record_absence", "remove_absence", "clear_absences"}:
                staff = self.s.get(Staff, action.staff_id)
                period = action.period if kind == "clear_absences" else action.day.replace(day=1)
                all_days = self.s.attendance(staff.id, {period})
                existing = (
                    None if kind == "clear_absences" else all_days.get(action.day.isoformat())
                )
                flags = {d: flag for d, flag in all_days.items()}
                if kind == "clear_absences":
                    flags.clear()
                elif kind == "remove_absence":
                    flags.pop(action.day.isoformat(), None)
                elif existing is None:
                    flags[action.day.isoformat()] = action.deduct
                month = self.db.scalar(
                    select(StaffMonth).where(
                        StaffMonth.household_id == self.s.scope,
                        StaffMonth.staff_id == staff.id,
                        StaffMonth.period == period,
                    )
                )
                if not month:
                    raise HTTPException(
                        422, "No salary record exists for that month; clarify the period"
                    )
                advances = list(
                    self.db.scalars(
                        select(Advance.amount).where(
                            Advance.household_id == self.s.scope, Advance.staff_id == staff.id
                        )
                    )
                )
                consequence = calculate_salary(month.salary, period, list(flags.values()), advances)
                preview = {
                    "label": staff.name,
                    **({"period": period} if kind == "clear_absences" else {"day": action.day}),
                    "before": {
                        "saved": all_days,
                        "salary_version": month.version,
                        "advance_fingerprint": fingerprint(advances),
                    },
                    "after": {
                        **(
                            {"removed_dates": sorted(all_days), "absence_count": 0}
                            if kind == "clear_absences"
                            else {
                                "absence": action.day.isoformat() in flags,
                                "deduct": flags.get(action.day.isoformat()),
                            }
                        ),
                        "remaining_salary": consequence.remaining,
                    },
                    "warning": (
                        "Saved deduction flags are preserved; "
                        "base spending and obligations do not change."
                    ),
                }
                month_key = f"attendance:{staff.id}:{period}"
                # Different calendar days are independent records. A whole-month
                # clear must still conflict with any day edit in that month.
                if kind == "clear_absences":
                    if any(target.startswith(month_key + ":") for target in targets):
                        raise HTTPException(422, "Do not combine a month clear with day edits")
                    key = month_key + ":all"
                else:
                    if month_key + ":all" in targets:
                        raise HTTPException(422, "Do not combine a month clear with day edits")
                    key = month_key + ":" + action.day.isoformat()
            elif kind == "add_advance":
                if action.amount <= 0:
                    raise HTTPException(422, "Advances must be positive")
                staff = self.s.get(Staff, action.staff_id)
                salary = self.s.salary(staff.id, self.s.period)
                current_advances = list(
                    self.db.scalars(
                        select(Advance.amount).where(
                            Advance.household_id == self.s.scope, Advance.staff_id == staff.id
                        )
                    )
                )
                flags = list(
                    self.db.scalars(
                        select(Absence.deduct).where(
                            Absence.household_id == self.s.scope,
                            Absence.staff_id == staff.id,
                            Absence.day >= self.s.period,
                            Absence.day < shift_month(self.s.period, 1),
                        )
                    )
                )
                net = calculate_salary(
                    salary.base, self.s.period, flags, current_advances + [action.amount]
                )
                preview = {
                    "label": staff.name,
                    "date": self.s.today,
                    "before": {
                        "remaining_salary": salary.remaining,
                        "advances": salary.advances,
                        "fingerprint": fingerprint(current_advances),
                    },
                    "after": {
                        "amount": action.amount,
                        "note": action.note,
                        "remaining_salary": net.remaining,
                    },
                    "warning": (
                        "Advances reduce future remaining salaries until removed; "
                        "no automatic settlement."
                    ),
                }
                key = f"advance:{staff.id}"
            elif kind == "pay_obligation":
                record = self.s.get(Obligation, action.obligation_id)
                if record.removed_at:
                    raise HTTPException(404, "Obligation was removed")
                if record.paid_at:
                    continue
                preview = {
                    "label": record.label,
                    "period": record.period,
                    "before": {"version": record.version, "paid": False},
                    "after": {"paid": True, "amount": record.amount},
                    "warning": "Spending remains unchanged. There is no payment undo.",
                }
                key = f"obligation:{record.id}"
            else:
                record = self.s.get(StaffMonth, action.staff_month_id)
                staff = self.s.get(Staff, record.staff_id)
                preview = {
                    "label": staff.name,
                    "period": record.period,
                    "before": {"version": record.version, "salary": record.salary},
                    "after": {"salary": action.amount},
                    "warning": (
                        "Original salary obligation is unchanged. General base expenses change."
                    ),
                }
                key = f"salary:{record.id}"
            if key in targets:
                raise HTTPException(
                    422, "Combine actions for the same record into one reviewed change"
                )
            targets.add(key)
            output.append({"action": args, "preview": serial(preview)})
        self.compound_salary_preview(output, include_comparison=include_comparison)
        return output

    def compound_salary_preview(self, output, *, include_comparison=True):
        """Show the final net salary for the entire atomic action set, not isolated deltas."""
        from datetime import date
        from uuid import UUID

        contexts = {}
        for item in output:
            action = item["action"]
            kind = action["kind"]
            if kind in {"record_absence", "remove_absence", "clear_absences", "add_advance"}:
                staff_id = UUID(action["staff_id"])
                period = (
                    date.fromisoformat(action["day"]).replace(day=1)
                    if "day" in action
                    else date.fromisoformat(action["period"])
                    if "period" in action
                    else self.s.period
                )
            elif kind == "update_salary":
                month = self.s.get(StaffMonth, UUID(action["staff_month_id"]))
                staff_id, period = month.staff_id, month.period
            else:
                continue
            contexts.setdefault((staff_id, period), []).append(item)
        for (staff_id, period), affected in contexts.items():
            month = self.db.scalar(
                select(StaffMonth).where(
                    StaffMonth.household_id == self.s.scope,
                    StaffMonth.staff_id == staff_id,
                    StaffMonth.period == period,
                )
            )
            flags = self.s.attendance(staff_id, {period})
            amounts = list(
                self.db.scalars(
                    select(Advance.amount).where(
                        Advance.household_id == self.s.scope, Advance.staff_id == staff_id
                    )
                )
            )
            base = month.salary
            original = calculate_salary(base, period, list(flags.values()), amounts)
            for change in output:
                action = change["action"]
                kind = action["kind"]
                if kind == "update_salary" and action["staff_month_id"] == str(month.id):
                    base = money(action["amount"])
                elif action.get("staff_id") == str(staff_id):
                    if kind == "add_advance":
                        amounts.append(money(action["amount"]))
                    elif kind == "clear_absences" and action["period"] == period.isoformat():
                        flags.clear()
                    elif action.get("day", "")[:7] == period.strftime("%Y-%m"):
                        if kind == "remove_absence":
                            flags.pop(action["day"], None)
                        elif kind == "record_absence":
                            flags.setdefault(action["day"], action["deduct"])
            final = calculate_salary(base, period, list(flags.values()), amounts)
            for item in affected:
                item["preview"]["before"]["base_salary"] = str(month.salary)
                item["preview"]["before"]["salary_version"] = month.version
                item["preview"]["after"].update(
                    {
                        "remaining_salary": str(final.remaining),
                        "base_salary": str(final.base),
                        "deductible_absences": final.deductible_absences,
                        "total_advance_deductions": str(final.advances),
                    }
                )
                if include_comparison:
                    item["preview"]["before"].update(
                        {
                            "absence_count": original.absences,
                            "deductible_absences": original.deductible_absences,
                            "remaining_salary": str(original.remaining),
                            "absence_deduction": str(original.deduction),
                            "total_advance_deductions": str(original.advances),
                        }
                    )
                    item["preview"]["after"].update(
                        {
                            "absence_count": final.absences,
                            "absence_deduction": str(final.deduction),
                        }
                    )

    def prepare(self, conversation_id, changes: ChangeSet, request_id: str | None = None):
        self.s.lock()
        self.s.get(Conversation, conversation_id)
        if request_id:
            existing = self.db.scalar(
                select(Approval).where(
                    Approval.household_id == self.s.scope,
                    Approval.conversation_id == conversation_id,
                    Approval.action_set["request_id"].astext == request_id,
                )
            )
            if existing:
                old_actions = [x["action"] for x in existing.action_set["changes"]]
                if fingerprint(old_actions) != fingerprint(
                    changes.model_dump(mode="json")["actions"]
                ):
                    raise HTTPException(
                        409, "Workflow retry must preserve the exact proposed actions"
                    )
                if existing.status != "pending":
                    return {
                        "approval": None,
                        "message": "This request was already reviewed.",
                        "status": existing.status,
                    }
                return self.present(existing)
        actions = self.preview(changes)
        if not actions:
            return {
                "approval": None,
                "message": "No changes required; the requested bills are already paid.",
            }
        proposal = {
            "changes": actions,
            "preview_version": 2,
            **({"request_id": request_id} if request_id else {}),
        }
        record = Approval(
            household_id=self.s.scope,
            user_id=self.s.user.id,
            conversation_id=conversation_id,
            action_set=proposal,
            digest=fingerprint(proposal),
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
        )
        self.db.add(record)
        self.db.flush()
        return self.present(record)

    def present(self, record):
        changes = record.action_set["changes"]
        if record.action_set.get("preview_version", 1) < 2:
            changes = self.legacy_display_comparisons(changes)
        return {
            "approval": str(record.id),
            "digest": record.digest,
            "expires_at": record.expires_at.isoformat(),
            "status": record.status,
            "changes": changes,
        }

    def legacy_display_comparisons(self, changes):
        """Derive display-only values from bound snapshots, never from today's DB state.

        The original action set and digest remain untouched for approval validation.
        Incomplete/inconsistent legacy snapshots fall back to the explicit older-preview UI.
        """
        from datetime import date

        display = json.loads(canonical(changes))
        attendance_kinds = {"record_absence", "remove_absence", "clear_absences"}
        for item in display:
            action, preview = item["action"], item["preview"]
            if action["kind"] not in attendance_kinds:
                continue
            before, after = preview["before"], preview["after"]
            try:
                period = date.fromisoformat(action.get("period", action.get("day"))).replace(day=1)
                saved = before["saved"]
                advance_after = money(after["total_advance_deductions"])
                added = sum(
                    (
                        money(c["action"]["amount"])
                        for c in changes
                        if c["action"]["kind"] == "add_advance"
                        and c["action"]["staff_id"] == action["staff_id"]
                    ),
                    Decimal("0.00"),
                )
                original = calculate_salary(
                    money(before["base_salary"]),
                    period,
                    list(saved.values()),
                    [money(advance_after - added)],
                )
                flags = dict(saved)
                for change in changes:
                    other = change["action"]
                    if other.get("staff_id") != action["staff_id"]:
                        continue
                    if other["kind"] == "clear_absences" and other["period"] == period.isoformat():
                        flags.clear()
                    elif other.get("day", "")[:7] == period.strftime("%Y-%m"):
                        if other["kind"] == "remove_absence":
                            flags.pop(other["day"], None)
                        elif other["kind"] == "record_absence":
                            flags.setdefault(other["day"], other["deduct"])
                final = calculate_salary(
                    money(after["base_salary"]), period, list(flags.values()), [advance_after]
                )
                if (
                    final.remaining != Decimal(after["remaining_salary"])
                    or final.deductible_absences != after["deductible_absences"]
                ):
                    continue
            except (KeyError, TypeError, ValueError, ArithmeticError, AttributeError):
                continue
            before.update(
                {
                    "absence_count": original.absences,
                    "deductible_absences": original.deductible_absences,
                    "remaining_salary": str(original.remaining),
                    "absence_deduction": str(original.deduction),
                    "total_advance_deductions": str(original.advances),
                }
            )
            after.update(
                {"absence_count": final.absences, "absence_deduction": str(final.deduction)}
            )
        return display

    def execute(self, identifier, digest: str, approved: bool):
        self.s.lock()
        record = self.s.get(Approval, identifier, lock=True)
        if (
            record.user_id != self.s.user.id
            or not secrets.compare_digest(record.digest, digest)
            or record.digest != fingerprint(record.action_set)
        ):
            raise HTTPException(403, "Approval does not match the exact reviewed changes")
        receipt = self.db.scalar(
            select(ActionReceipt).where(
                ActionReceipt.household_id == self.s.scope, ActionReceipt.approval_id == record.id
            )
        )
        if receipt:
            return {"status": "executed", "receipt": receipt.result, "replayed": True}
        if record.status != "pending":
            raise HTTPException(409, "This proposal is no longer pending")
        if not approved:
            record.status = "cancelled"
            self.db.commit()
            return {"status": "cancelled"}
        if record.expires_at <= datetime.now(UTC):
            record.status = "expired"
            self.db.commit()
            return {"status": "expired", "message": "Request a fresh proposal."}
        changes = ChangeSet.model_validate(
            {"actions": [x["action"] for x in record.action_set["changes"]]}
        )
        try:
            current = self.preview(
                changes, include_comparison=record.action_set.get("preview_version", 1) >= 2
            )
        except HTTPException:
            current = []
        if (
            fingerprint(
                {
                    "changes": current,
                    **(
                        {"preview_version": record.action_set["preview_version"]}
                        if "preview_version" in record.action_set
                        else {}
                    ),
                    **(
                        {"request_id": record.action_set["request_id"]}
                        if "request_id" in record.action_set
                        else {}
                    ),
                }
            )
            != record.digest
        ):
            record.status = "stale"
            self.db.commit()
            return {
                "status": "stale",
                "message": "Records changed since the preview. Review a fresh proposal.",
            }
        results = []
        # Preview validation precedes every write. Any failure rolls back the whole action set.
        for item in record.action_set["changes"]:
            action, preview = item["action"], item["preview"]
            kind = action["kind"]
            from uuid import UUID

            if kind == "add_staff":
                result = self.s.add_staff(
                    action["name"], UUID(preview["before"]["role_id"]), money(action["salary"])
                )
            elif kind in {"set_expense", "increment_expense"}:
                result = self.s.set_expense(
                    UUID(action["subcategory_id"]),
                    money(preview["after"]["amount"]),
                    preview["before"]["version"],
                )
            elif kind == "add_advance":
                result = self.s.save_advance(
                    UUID(action["staff_id"]), money(action["amount"]), action["note"]
                )
            elif kind in {"record_absence", "remove_absence", "clear_absences"}:
                from datetime import date

                day = date.fromisoformat(
                    action["period"] if kind == "clear_absences" else action["day"]
                )
                # The entire proposal was revalidated above under the household
                # lock. Include earlier approved day edits in this transaction.
                saved = self.s.attendance(UUID(action["staff_id"]), {day.replace(day=1)})
                selected = set(saved)
                if kind == "clear_absences":
                    selected.clear()
                elif kind == "record_absence":
                    selected.add(action["day"])
                else:
                    selected.discard(action["day"])
                self.s.set_attendance(
                    UUID(action["staff_id"]),
                    AttendanceInput(
                        saved=saved,
                        selected=list(selected),
                        visited_periods=[day.replace(day=1)],
                        deduct_new=action.get("deduct", False),
                    ),
                )
                result = {
                    **(
                        {"period": action["period"]}
                        if kind == "clear_absences"
                        else {"day": action["day"]}
                    ),
                    **preview["after"],
                }
            elif kind == "pay_obligation":
                result = self.s.pay(UUID(action["obligation_id"]), preview["before"]["version"])
            else:
                self.s.update_salary(
                    UUID(action["staff_month_id"]),
                    money(action["amount"]),
                    preview["before"]["version"],
                )
                result = preview["after"]
            results.append({"kind": kind, "result": result})
        outcome = serial({"approval": record.id, "digest": record.digest, "actions": results})
        self.db.add(ActionReceipt(household_id=self.s.scope, approval_id=record.id, result=outcome))
        record.status = "executed"
        self.s.audit("ai.approval.executed", record, after={"digest": record.digest})
        self.db.commit()  # Durable receipt makes graph checkpoint replay safe.
        return {"status": "executed", "receipt": outcome, "replayed": False}
