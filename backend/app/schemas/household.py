from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Amount = Annotated[Decimal, Field(ge=0, le=1_000_000_000, max_digits=12, decimal_places=2)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class ExpenseInput(Input):
    amount: Amount
    version: int | None = Field(default=None, ge=1)


class StaffInput(Input):
    name: str = Field(min_length=1, max_length=100)
    role_id: UUID
    salary: Amount


class SalaryInput(Input):
    salary: Amount
    version: int = Field(ge=1)


class AdvanceInput(Input):
    amount: Annotated[Decimal, Field(gt=0, le=1_000_000_000, max_digits=12, decimal_places=2)]
    note: str = Field(default="", max_length=300)
    version: int | None = Field(default=None, ge=1)


class AttendanceInput(Input):
    # Exact saved snapshot protects batch attendance edits from lost updates.
    saved: dict[date, bool]
    selected: list[date] = Field(max_length=366)
    visited_periods: list[date] = Field(min_length=1, max_length=24)
    deduct_new: bool = False


class VersionInput(Input):
    version: int = Field(ge=1)
