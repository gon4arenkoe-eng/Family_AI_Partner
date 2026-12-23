import calendar
import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.models import Role
from app.domains.identity.service import ActorHeader, resolve_actor

from .models import FamilyBudget, FamilyExpense

router = APIRouter(prefix="/economic", tags=["family budget"])
Db = Annotated[AsyncSession, Depends(get_db)]


def _today() -> date:
    return datetime.now(UTC).date()


def _month_start_today() -> date:
    return _today().replace(day=1)


EXPENSE_START_QUERY = Query(default_factory=_month_start_today)
EXPENSE_END_QUERY = Query(default_factory=_today)


def _can_manage(role: Role) -> None:
    if role not in (Role.OWNER, Role.ADULT):
        raise HTTPException(status_code=403, detail="Family budget is available to adults only")


def _month(value: date) -> date:
    if value.day != 1:
        raise HTTPException(status_code=422, detail="month must be the first day of a month")
    return value


def _currency(value: str) -> str:
    value = value.upper()
    if len(value) != 3 or not value.isalpha() or not value.isascii():
        raise ValueError("currency must be a 3-letter ISO code")
    return value


class BudgetInput(BaseModel):
    month: date
    category: str = Field(min_length=1, max_length=80)
    currency: str = "RUB"
    amount_minor: int = Field(gt=0, le=2_000_000_000)

    @field_validator("month")
    @classmethod
    def month_start(cls, value: date) -> date:
        if value.day != 1:
            raise ValueError("month must be the first day of a month")
        return value

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        return _currency(value)

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("category cannot be empty")
        return value


class ExpenseInput(BaseModel):
    occurred_on: date = Field(default_factory=_today)
    category: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=240)
    currency: str = "RUB"
    amount_minor: int = Field(gt=0, le=2_000_000_000)
    recurring_day: int | None = Field(default=None, ge=1, le=31)
    recurring_until: date | None = None

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        return _currency(value)

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("category cannot be empty")
        return value


def _budget_dict(row: FamilyBudget) -> dict:
    return {
        "id": str(row.id),
        "month": row.month.isoformat(),
        "category": row.category,
        "currency": row.currency,
        "amount_minor": row.amount_minor,
        "created_by": str(row.created_by),
    }


def _expense_dict(row: FamilyExpense) -> dict:
    return {
        "id": str(row.id),
        "occurred_on": row.occurred_on.isoformat(),
        "category": row.category,
        "description": row.description,
        "currency": row.currency,
        "amount_minor": row.amount_minor,
        "recurring_day": row.recurring_day,
        "recurring_until": row.recurring_until.isoformat() if row.recurring_until else None,
        "created_by": str(row.created_by),
    }


@router.get("/budgets")
async def list_budgets(db: Db, actor_header: ActorHeader = None, month: date | None = None):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    stmt = select(FamilyBudget).where(FamilyBudget.family_id == actor.family_id)
    if month is not None:
        stmt = stmt.where(FamilyBudget.month == _month(month))
    rows = (await db.scalars(stmt.order_by(FamilyBudget.month.desc(), FamilyBudget.category))).all()
    return [_budget_dict(row) for row in rows]


@router.put("/budgets")
async def put_budget(body: BudgetInput, db: Db, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    row = await db.scalar(
        select(FamilyBudget).where(
            FamilyBudget.family_id == actor.family_id,
            FamilyBudget.month == body.month,
            FamilyBudget.category == body.category,
            FamilyBudget.currency == body.currency,
        )
    )
    if row is None:
        row = FamilyBudget(
            family_id=actor.family_id,
            created_by=actor.id,
            month=body.month,
            category=body.category,
            currency=body.currency,
            amount_minor=body.amount_minor,
        )
        db.add(row)
    else:
        row.amount_minor = body.amount_minor
        row.created_by = actor.id
    await db.commit()
    await db.refresh(row)
    return _budget_dict(row)


@router.delete("/budgets/{budget_id}", status_code=204)
async def remove_budget(budget_id: uuid.UUID, db: Db, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    result = await db.execute(
        delete(FamilyBudget).where(
            FamilyBudget.id == budget_id,
            FamilyBudget.family_id == actor.family_id,
        )
    )
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="Budget not found")
    await db.commit()


@router.get("/expenses")
async def list_expenses(
    db: Db,
    actor_header: ActorHeader = None,
    start: date = EXPENSE_START_QUERY,
    end: date = EXPENSE_END_QUERY,
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    limit: int = Query(default=200, ge=1, le=500),
):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    if start > end or (end - start).days > 366:
        raise HTTPException(status_code=422, detail="date range must be ordered and no longer than 367 days")
    stmt = select(FamilyExpense).where(
        FamilyExpense.family_id == actor.family_id,
        FamilyExpense.occurred_on >= start,
        FamilyExpense.occurred_on <= end,
    )
    if currency:
        stmt = stmt.where(FamilyExpense.currency == _currency(currency))
    rows = (
        await db.scalars(
            stmt.order_by(FamilyExpense.occurred_on.desc(), FamilyExpense.created_at.desc()).limit(limit)
        )
    ).all()
    return [_expense_dict(row) for row in rows]


@router.post("/expenses", status_code=201)
async def add_expense(body: ExpenseInput, db: Db, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    if body.occurred_on > _today():
        raise HTTPException(
            status_code=422,
            detail="occurred_on cannot be in the future; use a recurring expense for forecasts",
        )
    if body.recurring_until and not body.recurring_day:
        raise HTTPException(status_code=422, detail="recurring_until requires recurring_day")
    if body.recurring_until and body.recurring_until < body.occurred_on:
        raise HTTPException(status_code=422, detail="recurring_until cannot precede occurred_on")
    row = FamilyExpense(
        family_id=actor.family_id,
        created_by=actor.id,
        occurred_on=body.occurred_on,
        category=body.category,
        description=body.description.strip(),
        currency=body.currency,
        amount_minor=body.amount_minor,
        recurring_day=body.recurring_day,
        recurring_until=body.recurring_until,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _expense_dict(row)


@router.delete("/expenses/{expense_id}", status_code=204)
async def remove_expense(expense_id: uuid.UUID, db: Db, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    result = await db.execute(
        delete(FamilyExpense).where(
            FamilyExpense.id == expense_id,
            FamilyExpense.family_id == actor.family_id,
        )
    )
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="Expense not found")
    await db.commit()


def _next_month(month: date) -> date:
    return date(month.year + (month.month == 12), month.month % 12 + 1, 1)


def _recurrences_for_month(expenses: list[FamilyExpense], month: date, currency: str) -> dict[str, int]:
    totals: dict[str, int] = {}
    if month < _today().replace(day=1):
        return totals
    month_end = date(month.year, month.month, calendar.monthrange(month.year, month.month)[1])
    for expense in expenses:
        if expense.currency != currency or expense.recurring_day is None:
            continue
        effective_start = _next_month(expense.occurred_on.replace(day=1))
        if month < effective_start:
            continue
        if month <= expense.occurred_on.replace(day=1):
            continue
        day = min(expense.recurring_day, calendar.monthrange(month.year, month.month)[1])
        due_date = date(month.year, month.month, day)
        if (expense.recurring_until and due_date > expense.recurring_until) or due_date > month_end:
            continue
        if month == _today().replace(day=1) and due_date <= _today():
            continue
        totals[expense.category] = totals.get(expense.category, 0) + expense.amount_minor
    return totals


def _project_category_spend(spent: int, elapsed_days: int, total_days: int, recurring_remaining: int) -> int:
    projected = (spent * total_days + elapsed_days - 1) // elapsed_days if elapsed_days else 0
    return max(projected, spent) + recurring_remaining


@router.get("/forecast")
async def forecast(
    db: Db,
    actor_header: ActorHeader = None,
    month: date | None = None,
    currency: str = Query(default="RUB", min_length=3, max_length=3),
):
    actor = await resolve_actor(db, actor_header)
    _can_manage(actor.role)
    month = _month(month or _today().replace(day=1))
    currency = _currency(currency)
    today = _today()
    days_in_month = calendar.monthrange(month.year, month.month)[1]
    month_end = date(month.year, month.month, days_in_month)
    future_month = month > today.replace(day=1)
    rows = (
        await db.scalars(
            select(FamilyBudget).where(
                FamilyBudget.family_id == actor.family_id,
                FamilyBudget.month == month,
                FamilyBudget.currency == currency,
            )
        )
    ).all()
    spend_rows = (
        await db.scalars(
            select(FamilyExpense).where(
                FamilyExpense.family_id == actor.family_id,
                FamilyExpense.currency == currency,
                FamilyExpense.occurred_on >= month,
                FamilyExpense.occurred_on <= month_end,
            )
        )
    ).all()
    recurring_rows = (
        await db.scalars(
            select(FamilyExpense).where(
                FamilyExpense.family_id == actor.family_id,
                FamilyExpense.currency == currency,
                FamilyExpense.recurring_day.is_not(None),
                FamilyExpense.occurred_on < month,
            )
        )
    ).all()
    recurring = _recurrences_for_month(recurring_rows, month, currency)
    actual: dict[str, int] = {}
    for item in spend_rows:
        if item.occurred_on > today:
            continue
        actual[item.category] = actual.get(item.category, 0) + item.amount_minor
    categories = set(actual) | set(recurring) | {r.category for r in rows}
    budget_by_category = {r.category: r.amount_minor for r in rows}
    budget_id_by_category = {r.category: str(r.id) for r in rows}
    forecast_rows = []
    elapsed = (
        0
        if future_month
        else days_in_month
        if month < today.replace(day=1)
        else min(today.day, days_in_month)
    )
    for category in sorted(categories):
        spent = actual.get(category, 0)
        # Linear month-to-date projection; planned recurring items are added separately.
        projected = _project_category_spend(spent, elapsed, days_in_month, recurring.get(category, 0))
        target = budget_by_category.get(category)
        forecast_rows.append(
            {
                "category": category,
                "budget_id": budget_id_by_category.get(category),
                "budget_minor": target,
                "spent_minor": spent,
                "recurring_remaining_minor": recurring.get(category, 0),
                "forecast_minor": projected,
                "variance_minor": (target - projected) if target is not None else None,
            }
        )
    return {
        "month": month.isoformat(),
        "currency": currency,
        "as_of": today.isoformat(),
        "days_in_month": days_in_month,
        "days_elapsed": elapsed,
        "budget_total_minor": sum(budget_by_category.values()),
        "spent_total_minor": sum(actual.values()),
        "forecast_total_minor": sum(r["forecast_minor"] for r in forecast_rows),
        "categories": forecast_rows,
        "method": "month_to_date_linear_projection_plus_known_recurring_expenses",
    }
