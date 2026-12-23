from datetime import date

import pytest
from pydantic import ValidationError

from app.domains.economic.api import (
    BudgetInput,
    ExpenseInput,
    _can_manage,
    _next_month,
    _project_category_spend,
    _recurrences_for_month,
)
from app.domains.economic.models import FamilyExpense
from app.domains.identity.models import Role


def test_budget_requires_month_start_and_positive_minor_units():
    valid = BudgetInput(month=date(2026, 10, 1), category="Продукты", amount_minor=300000)
    assert valid.currency == "RUB"
    with pytest.raises(ValidationError):
        BudgetInput(month=date(2026, 10, 2), category="Продукты", amount_minor=300000)
    with pytest.raises(ValidationError):
        BudgetInput(month=date(2026, 10, 1), category="Продукты", amount_minor=0)


def test_currency_is_normalized_and_invalid_code_rejected():
    assert (
        BudgetInput(month=date(2026, 10, 1), category="food", currency="usd", amount_minor=100).currency
        == "USD"
    )
    with pytest.raises(ValidationError):
        ExpenseInput(category="food", currency="EURO", amount_minor=100)


def test_recurring_expense_estimate_clamps_day_and_honors_end_date():
    recurring = FamilyExpense(
        occurred_on=date(2026, 1, 31),
        recurring_day=31,
        recurring_until=date(2027, 2, 28),
        category="Аренда",
        currency="RUB",
        amount_minor=75000,
    )
    assert _next_month(date(2026, 12, 1)) == date(2027, 1, 1)
    assert _recurrences_for_month([recurring], date(2027, 1, 1), "RUB") == {"Аренда": 75000}
    assert _recurrences_for_month([recurring], date(2027, 2, 1), "RUB") == {"Аренда": 75000}
    assert _recurrences_for_month([recurring], date(2027, 3, 1), "RUB") == {}


def test_projection_rounds_up_and_includes_known_future_recurring_amount():
    assert _project_category_spend(1000, 10, 30, 250) == 3250
    assert _project_category_spend(5000, 0, 31, 1000) == 6000
    assert _project_category_spend(1000, 30, 30, 0) == 1000


@pytest.mark.parametrize("role", [Role.OWNER, Role.ADULT])
def test_budget_access_allows_adults(role):
    _can_manage(role)


@pytest.mark.parametrize("role", [Role.TEEN, Role.CHILD, Role.GUEST])
def test_budget_access_rejects_minors_and_guests(role):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        _can_manage(role)
    assert exc.value.status_code == 403
