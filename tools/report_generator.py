
from datetime import datetime
import calendar

from tools.expense_analyzer import (
    get_monthly_summary,
    get_category_spending,
)
from tools.budget_optimizer import get_budget_summary
from tools.savings_calculator import (
    get_savings_goals,
    calculate_goal_progress,
)


def validate_month(month):
    """Validate a month in YYYY-MM format."""
    try:
        datetime.strptime(month, "%Y-%m")
        return True
    except (ValueError, TypeError):
        raise ValueError("Month must be in YYYY-MM format.")


def validate_year(year):
    """Validate a year."""
    try:
        year = int(year)
        if year < 2000 or year > 2100:
            raise ValueError
        return year
    except (ValueError, TypeError):
        raise ValueError("Year must be between 2000 and 2100.")


def generate_monthly_report(month):
    """Generate a complete financial report for one month."""
    validate_month(month)

    summary = get_monthly_summary(month)
    categories = get_category_spending(month)
    budget = get_budget_summary(month)

    return {
        "report_type": "monthly",
        "period": month,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": summary,
        "category_breakdown": categories,
        "budget_performance": budget,
    }


def generate_yearly_report(year):
    """Generate an annual report by combining monthly summaries."""
    year = validate_year(year)

    monthly_reports = []

    total_income = 0
    total_expenses = 0
    total_transactions = 0

    for month_number in range(1, 13):
        month = f"{year}-{month_number:02d}"
        summary = get_monthly_summary(month)

        monthly_reports.append({
            "month": month,
            "month_name": calendar.month_name[month_number],
            "income": summary.get("total_income", 0),
            "expenses": summary.get("total_expenses", 0),
            "balance": summary.get("balance", 0),
            "transactions": summary.get("total_transactions", 0),
        })

        total_income += summary.get("total_income", 0)
        total_expenses += summary.get("total_expenses", 0)
        total_transactions += summary.get("total_transactions", 0)

    return {
        "report_type": "yearly",
        "period": str(year),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "balance": total_income - total_expenses,
            "total_transactions": total_transactions,
            "savings_rate": (
                ((total_income - total_expenses) / total_income) * 100
                if total_income > 0 else 0
            ),
        },
        "monthly_breakdown": monthly_reports,
    }


def generate_savings_report():
    """Generate a report covering all savings goals."""
    goals = get_savings_goals()

    goal_reports = []

    total_target = 0
    total_saved = 0
    total_remaining = 0

    for goal in goals:
        goal_id = goal.get("id")

        if goal_id is None:
            continue

        progress = calculate_goal_progress(goal_id)

        goal_reports.append(progress)

        total_target += progress.get("target_amount", 0)
        total_saved += progress.get("current_amount", 0)
        total_remaining += progress.get("remaining_amount", 0)

    return {
        "report_type": "savings",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "total_goals": len(goal_reports),
            "total_target": total_target,
            "total_saved": total_saved,
            "total_remaining": total_remaining,
        },
        "goals": goal_reports,
    }


def generate_full_financial_report(month):
    """Generate a combined report for a selected month."""
    monthly = generate_monthly_report(month)
    savings = generate_savings_report()

    return {
        "report_type": "full_financial",
        "period": month,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "monthly_report": monthly,
        "savings_report": savings,
    }
