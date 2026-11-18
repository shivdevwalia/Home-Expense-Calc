"""Closed, typed operation vocabulary. Neither tools nor models accept tenant IDs or SQL."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.household import Amount, Input


class SetExpense(Input):
    kind: Literal["set_expense"]
    subcategory_id: UUID
    amount: Amount


class IncrementExpense(Input):
    kind: Literal["increment_expense"]
    subcategory_id: UUID
    amount: Amount


class RecordAbsence(Input):
    kind: Literal["record_absence"]
    staff_id: UUID = Field(
        description="Lasting staff identity from read staff_id/identity; not monthly id"
    )
    day: date
    deduct: bool = False


class RemoveAbsence(Input):
    kind: Literal["remove_absence"]
    staff_id: UUID = Field(
        description="Lasting staff identity from read staff_id/identity; not monthly id"
    )
    day: date


class ClearAbsences(Input):
    kind: Literal["clear_absences"]
    staff_id: UUID = Field(description="Lasting staff identity, not the monthly salary record ID")
    period: date = Field(description="First day of the exact accounting month, YYYY-MM-01")

    @field_validator("period")
    @classmethod
    def first_day(cls, value):
        if value.day != 1:
            raise ValueError("Use the first day of the reviewed month")
        return value


class AddAdvance(Input):
    kind: Literal["add_advance"]
    staff_id: UUID = Field(
        description="Lasting staff identity from read staff_id/identity; not monthly id"
    )
    amount: Amount
    note: str = Field(default="", max_length=300)


class PayObligation(Input):
    kind: Literal["pay_obligation"]
    obligation_id: UUID


class UpdateSalary(Input):
    kind: Literal["update_salary"]
    staff_month_id: UUID
    amount: Amount


class AddStaff(Input):
    kind: Literal["add_staff"]
    name: str = Field(min_length=1, max_length=100)
    role: str = Field(
        min_length=1, max_length=100, description="Exact available household staff role name"
    )
    salary: Amount = Field(
        description="Monthly base pay in INR exactly as requested; no minimum salary is assumed"
    )

    @field_validator("name", "role")
    @classmethod
    def trim_nonblank(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Enter a nonempty name and role")
        return value


Action = Annotated[
    SetExpense
    | IncrementExpense
    | RecordAbsence
    | RemoveAbsence
    | ClearAbsences
    | AddAdvance
    | PayObligation
    | UpdateSalary
    | AddStaff,
    Field(discriminator="kind"),
]


class ChangeSet(Input):
    actions: list[Action] = Field(min_length=1, max_length=8)


# Model-facing references are resolved inside the authenticated household before
# the normal UUID-only ChangeSet reaches approval or business services.
StaffReference = UUID | Annotated[str, Field(pattern=r"^staff_[0-9a-f]{12}$")]


class ToolRecordAbsence(RecordAbsence):
    staff_id: StaffReference = Field(
        description="Copy the exact staff_ref from the latest staff read"
    )


class ToolRemoveAbsence(RemoveAbsence):
    staff_id: StaffReference = Field(
        description="Copy the exact staff_ref from the latest staff read"
    )


class ToolClearAbsences(ClearAbsences):
    staff_id: StaffReference = Field(
        description="Copy the exact staff_ref from the latest staff read"
    )


class ToolAddAdvance(AddAdvance):
    staff_id: StaffReference = Field(
        description="Copy the exact staff_ref from the latest staff read"
    )


ToolAction = Annotated[
    SetExpense
    | IncrementExpense
    | ToolRecordAbsence
    | ToolRemoveAbsence
    | ToolClearAbsences
    | ToolAddAdvance
    | PayObligation
    | UpdateSalary
    | AddStaff,
    Field(discriminator="kind"),
]


class ToolChangeSet(Input):
    actions: list[ToolAction] = Field(min_length=1, max_length=8)


class ApprovalDecision(Input):
    digest: str = Field(min_length=64, max_length=64)
    approved: bool = Field(strict=True)
