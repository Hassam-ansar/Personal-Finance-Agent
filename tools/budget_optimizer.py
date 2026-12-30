
from datetime import datetime

from database.db import (
    execute_query,
    fetch_all,
    fetch_one,
)


# ============================================
# VALIDATION
# ============================================

def validate_month(month):
    """Validate month in YYYY-MM format."""

    try:
        parsed_month = datetime.strptime(
            month,
            "%Y-%m"
        )

        return parsed_month.strftime("%Y-%m")

    except (TypeError, ValueError):
        raise ValueError(
            "Month must use YYYY-MM format, e.g. 2026-11."
        )


def validate_budget_amount(amount):
    """Validate a monthly budget amount."""

    try:
        amount = float(amount)

    except (TypeError, ValueError):
        raise ValueError(
            "Budget amount must be a valid number."
        )

    if amount <= 0:
        raise ValueError(
            "Budget amount must be greater than zero."
        )

    return amount


def validate_expense_category(category_id):
    """Ensure the selected category is an expense category."""

    try:
        category_id = int(category_id)

    except (TypeError, ValueError):
        raise ValueError("Invalid category ID.")

    category = fetch_one(
        """
        SELECT id, name, category_type
        FROM categories
        WHERE id = ?
        """,
        (category_id,)
    )

    if category is None:
        raise ValueError("Category does not exist.")

    if category["category_type"] != "expense":
        raise ValueError(
            "Budgets can only be created for expense categories."
        )

    return category_id


# ============================================
# CREATE OR UPDATE BUDGET
# ============================================

def set_budget(category_id, month, budget_amount):
    """
    Create a monthly category budget.

    If a budget already exists for that category
    and month, update its amount instead.
    """

    category_id = validate_expense_category(
        category_id
    )

    month = validate_month(month)

    budget_amount = validate_budget_amount(
        budget_amount
    )

    existing = fetch_one(
        """
        SELECT id
        FROM budgets
        WHERE category_id = ?
        AND month = ?
        """,
        (category_id, month)
    )

    if existing:

        execute_query(
            """
            UPDATE budgets

            SET
                budget_amount = ?,
                updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (
                budget_amount,
                existing["id"]
            )
        )

        return existing["id"]

    budget_id = execute_query(
        """
        INSERT INTO budgets (
            category_id,
            month,
            budget_amount
        )

        VALUES (?, ?, ?)
        """,
        (
            category_id,
            month,
            budget_amount
        )
    )

    return budget_id


# ============================================
# GET BUDGETS
# ============================================

def get_budgets(month):
    """
    Retrieve all budgets for a month,
    including actual expenses.
    """

    month = validate_month(month)

    return fetch_all(
        """
        SELECT

            b.id,
            b.category_id,
            c.name AS category,
            b.month,
            b.budget_amount,

            COALESCE(
                SUM(t.amount),
                0
            ) AS actual_spending,

            b.budget_amount - COALESCE(
                SUM(t.amount),
                0
            ) AS remaining_amount

        FROM budgets b

        JOIN categories c
            ON b.category_id = c.id

        LEFT JOIN transactions t
            ON t.category_id = b.category_id
            AND t.transaction_type = 'expense'
            AND substr(t.transaction_date, 1, 7) = b.month

        WHERE b.month = ?

        GROUP BY
            b.id,
            b.category_id,
            c.name,
            b.month,
            b.budget_amount

        ORDER BY c.name
        """,
        (month,)
    )


# ============================================
# GET SINGLE BUDGET
# ============================================

def get_budget(budget_id):
    """Retrieve one budget using its ID."""

    return fetch_one(
        """
        SELECT
            b.id,
            b.category_id,
            c.name AS category,
            b.month,
            b.budget_amount

        FROM budgets b

        JOIN categories c
            ON b.category_id = c.id

        WHERE b.id = ?
        """,
        (int(budget_id),)
    )


# ============================================
# DELETE BUDGET
# ============================================

def delete_budget(budget_id):
    """Delete an existing budget."""

    budget_id = int(budget_id)

    existing = get_budget(budget_id)

    if existing is None:
        raise ValueError("Budget not found.")

    execute_query(
        """
        DELETE FROM budgets
        WHERE id = ?
        """,
        (budget_id,)
    )

    return True


# ============================================
# MONTHLY BUDGET SUMMARY
# ============================================

def get_budget_summary(month):
    """Calculate total budget and actual spending."""

    month = validate_month(month)

    budgets = get_budgets(month)

    total_budget = sum(
        item["budget_amount"]
        for item in budgets
    )

    total_spending = sum(
        item["actual_spending"]
        for item in budgets
    )

    remaining_budget = (
        total_budget - total_spending
    )

    exceeded_categories = [
        item["category"]
        for item in budgets
        if item["actual_spending"] > item["budget_amount"]
    ]

    return {
        "month": month,
        "total_budget": total_budget,
        "total_spending": total_spending,
        "remaining_budget": remaining_budget,
        "total_categories": len(budgets),
        "exceeded_categories": exceeded_categories,
    }
