"""Deterministic financial rules shared by API routes and AI tools; no LLM arithmetic."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def money(value: str | Decimal | int) -> Decimal:
    if isinstance(value, (float, bool)):
        raise ValueError("Pass decimal strings, never binary floating-point money")
    result = Decimal(value)
    if not result.is_finite() or result < ZERO or result > Decimal("1000000000"):
        raise ValueError("Amount must be finite and between zero and one billion")
    if result != result.quantize(CENT):
        raise ValueError("Amount must have at most two decimal places")
    return result.quantize(CENT)


@dataclass(frozen=True)
class SalaryResult:
    base: Decimal
    days: int
    absences: int
    deductible_absences: int
    advances: Decimal
    deduction: Decimal
    remaining: Decimal


def calculate_salary(
    base: Decimal, period: date, absence_flags: list[bool], all_time_advances: list[Decimal]
) -> SalaryResult:
    advances = sum((money(x) for x in all_time_advances), ZERO)
    return salary_result(base, period, len(absence_flags), sum(absence_flags), advances)


def salary_result(
    base: Decimal, period: date, absences: int, deductible: int, advances: Decimal
) -> SalaryResult:
    base = money(base)
    days = monthrange(period.year, period.month)[1]
    deduction = base * deductible / days
    net = max(ZERO, (base - deduction - advances).quantize(Decimal("1"), ROUND_HALF_UP))
    return SalaryResult(base, days, absences, deductible, advances, deduction, net)


def monthly_average(months: list[tuple[Decimal, bool]]) -> Decimal:
    qualified = [amount for amount, has_records in months if has_records]
    if not qualified:
        return ZERO
    return (sum(qualified, ZERO) / len(qualified)).quantize(Decimal("1"), ROUND_FLOOR)


def aging(obligations: list[tuple[date, Decimal]], today: date) -> dict[str, Decimal]:
    # Documented DST correction: calendar dates, not elapsed milliseconds.
    result = {"total": ZERO, "recent": ZERO, "older": ZERO}
    for period, amount in obligations:
        days = (today - period.replace(day=1)).days
        result["total"] += amount
        if 0 <= days < 30:
            result["recent"] += amount
        elif 30 <= days < 60:
            result["older"] += amount
    return result


def spending_increased(current: Decimal, previous: Decimal) -> bool:
    return previous > ZERO and current * 100 > previous * 115
