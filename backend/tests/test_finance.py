from datetime import date
from decimal import Decimal

import pytest

from app.services.finance import aging, calculate_salary, money, monthly_average, spending_increased


def test_original_salary_example_and_all_time_advances():
    result = calculate_salary(
        money("9000"), date(2026, 11, 1), [True, False, True], [money("1000")]
    )
    assert result.remaining == Decimal("7400")
    assert result.absences == 3
    assert result.deductible_absences == 2
    assert result.deduction == Decimal("600")


def test_leap_year_unrounded_daily_rate_and_clamping():
    result = calculate_salary(money("9000"), date(2024, 2, 1), [True], [])
    assert result.days == 29
    assert result.remaining == Decimal("8690")
    assert calculate_salary(money("9000"), date(2026, 11, 1), [], [money("10000")]).remaining == 0


def test_average_includes_zero_records_excludes_empty_months():
    assert (
        monthly_average([(money("10000"), True), (money("0"), False), (money("14000"), True)])
        == 12000
    )
    assert (
        monthly_average([(money("10000"), True), (money("0"), True), (money("14000"), True)])
        == 8000
    )
    assert monthly_average([]) == 0


def test_aging_exact_boundaries_future_and_old_obligations():
    result = aging(
        [
            (date(2026, 10, 1), money("100")),
            (date(2026, 9, 1), money("200")),
            (date(2026, 12, 1), money("300")),
        ],
        date(2026, 10, 31),
    )
    assert result == {"total": Decimal("600"), "recent": Decimal("0"), "older": Decimal("100")}


def test_spending_threshold_is_strict():
    assert not spending_increased(money("11500"), money("10000"))
    assert spending_increased(money("11501"), money("10000"))
    assert not spending_increased(money("1"), money("0"))


@pytest.mark.parametrize("value", [1.2, "1.001", "-1", "NaN", "Infinity", "1000000001"])
def test_reject_unsafe_money(value):
    with pytest.raises(ValueError):
        money(value)
