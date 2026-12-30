
import pytest

import tools.expense_analyzer as expense
import tools.budget_optimizer as budget
import tools.savings_calculator as savings


# =====================================================
# MONTHLY FINANCIAL SUMMARY
# =====================================================

def test_monthly_summary_calculates_balance(monkeypatch):
    """Income minus expenses must equal the balance."""

    monkeypatch.setattr(
        expense,
        "fetch_one",
        lambda *args, **kwargs: {
            "total_income": 100000,
            "total_expenses": 30000,
            "total_transactions": 5,
            "income_count": 2,
            "expense_count": 3,
        },
    )

    result = expense.get_monthly_summary("2026-11")

    assert result["total_income"] == 100000
    assert result["total_expenses"] == 30000
    assert result["balance"] == 70000

    assert result["savings_rate"] == 70
    assert result["total_transactions"] == 5


def test_monthly_summary_handles_zero_income(monkeypatch):
    """Savings rate must not divide by zero."""

    monkeypatch.setattr(
        expense,
        "fetch_one",
        lambda *args, **kwargs: {
            "total_income": 0,
            "total_expenses": 0,
            "total_transactions": 0,
            "income_count": None,
            "expense_count": None,
        },
    )

    result = expense.get_monthly_summary("2026-11")

    assert result["total_income"] == 0
    assert result["total_expenses"] == 0
    assert result["balance"] == 0
    assert result["savings_rate"] == 0
    assert result["total_transactions"] == 0


def test_monthly_summary_detects_negative_balance(monkeypatch):
    """Expenses greater than income must produce a negative balance."""

    monkeypatch.setattr(
        expense,
        "fetch_one",
        lambda *args, **kwargs: {
            "total_income": 20000,
            "total_expenses": 25000,
            "total_transactions": 4,
            "income_count": 1,
            "expense_count": 3,
        },
    )

    result = expense.get_monthly_summary("2026-11")

    assert result["balance"] == -5000
    assert result["savings_rate"] == -25


def test_monthly_summary_rejects_invalid_month():
    """Invalid month formats must be rejected."""

    with pytest.raises(ValueError):
        expense.get_monthly_summary("2026-13")


# =====================================================
# BUDGET ACCURACY
# =====================================================

def test_budget_summary_calculates_remaining_amount(monkeypatch):
    """Total remaining budget must be calculated correctly."""

    monkeypatch.setattr(
        budget,
        "get_budgets",
        lambda month: [
            {
                "budget_amount": 10000,
                "actual_spending": 7000,
                "category": "Food",
            },
            {
                "budget_amount": 15000,
                "actual_spending": 8000,
                "category": "Transport",
            },
        ],
    )

    result = budget.get_budget_summary("2026-11")

    assert result["total_budget"] == 25000
    assert result["total_spending"] == 15000
    assert result["remaining_budget"] == 10000

    assert result["total_categories"] == 2
    assert result["exceeded_categories"] == []


def test_budget_summary_detects_overspending(monkeypatch):
    """Categories exceeding their budget must be identified."""

    monkeypatch.setattr(
        budget,
        "get_budgets",
        lambda month: [
            {
                "budget_amount": 10000,
                "actual_spending": 12000,
                "category": "Food",
            },
            {
                "budget_amount": 15000,
                "actual_spending": 10000,
                "category": "Transport",
            },
        ],
    )

    result = budget.get_budget_summary("2026-11")

    assert result["total_budget"] == 25000
    assert result["total_spending"] == 22000
    assert result["remaining_budget"] == 3000

    assert result["exceeded_categories"] == ["Food"]


def test_budget_summary_handles_no_budgets(monkeypatch):
    """No budget records must produce zero totals."""

    monkeypatch.setattr(
        budget,
        "get_budgets",
        lambda month: [],
    )

    result = budget.get_budget_summary("2026-11")

    assert result["total_budget"] == 0
    assert result["total_spending"] == 0
    assert result["remaining_budget"] == 0
    assert result["total_categories"] == 0
    assert result["exceeded_categories"] == []


# =====================================================
# SAVINGS GOAL ACCURACY
# =====================================================

def test_savings_goal_progress_calculation(monkeypatch):
    """Verify goal percentage and remaining amount."""

    monkeypatch.setattr(
        savings,
        "get_savings_goal",
        lambda goal_id: {
            "id": goal_id,
            "goal_name": "Emergency Fund",
            "target_amount": 10000,
            "current_amount": 4000,
            "target_date": None,
            "status": "active",
        },
    )

    result = savings.calculate_goal_progress(
        1,
        as_of="2026-12-21",
    )

    assert result["target_amount"] == 10000
    assert result["current_amount"] == 4000
    assert result["remaining_amount"] == 6000
    assert result["progress_percentage"] == 40

    assert result["deadline_status"] == "no_deadline"


def test_completed_savings_goal_progress(monkeypatch):
    """A completed goal must show 100% progress."""

    monkeypatch.setattr(
        savings,
        "get_savings_goal",
        lambda goal_id: {
            "id": goal_id,
            "goal_name": "Laptop Fund",
            "target_amount": 20000,
            "current_amount": 22000,
            "target_date": "2026-12-15",
            "status": "completed",
        },
    )

    result = savings.calculate_goal_progress(
        2,
        as_of="2026-12-21",
    )

    assert result["remaining_amount"] == 0
    assert result["progress_percentage"] == 100
    assert result["deadline_status"] == "completed"


def test_overdue_savings_goal(monkeypatch):
    """An unfinished goal past its deadline must be overdue."""

    monkeypatch.setattr(
        savings,
        "get_savings_goal",
        lambda goal_id: {
            "id": goal_id,
            "goal_name": "Emergency Fund",
            "target_amount": 10000,
            "current_amount": 4000,
            "target_date": "2026-12-15",
            "status": "active",
        },
    )

    result = savings.calculate_goal_progress(
        1,
        as_of="2026-12-21",
    )

    assert result["deadline_status"] == "overdue"
    assert result["days_remaining"] == -6
    assert result["remaining_amount"] == 6000

    assert result["daily_required"] is None
    assert result["weekly_required"] is None
    assert result["monthly_required"] is None


def test_upcoming_savings_goal_requirements(monkeypatch):
    """Verify estimated contributions for an upcoming goal."""

    monkeypatch.setattr(
        savings,
        "get_savings_goal",
        lambda goal_id: {
            "id": goal_id,
            "goal_name": "Laptop Fund",
            "target_amount": 10000,
            "current_amount": 4000,
            "target_date": "2026-12-31",
            "status": "active",
        },
    )

    result = savings.calculate_goal_progress(
        3,
        as_of="2026-12-21",
    )

    assert result["deadline_status"] == "upcoming"
    assert result["days_remaining"] == 10
    assert result["remaining_amount"] == 6000

    assert result["daily_required"] == 600
    assert result["weekly_required"] == 4200
    assert result["monthly_required"] == 6000
