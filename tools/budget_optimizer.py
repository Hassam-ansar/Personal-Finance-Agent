from datetime import datetime

from database.db import (
    execute_query,
    fetch_all,
    fetch_one,
)
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)
from database.supabase_helpers import (
    get_user_categories_map,
    month_bounds,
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

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("categories")
            .select("id, name, category_type")
            .eq("id", category_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        category = rows[0] if rows else None
    else:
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

    if is_supabase_mode():
        client = get_active_supabase_client()
        existing_rows = (
            client.table("budgets")
            .select("id")
            .eq("category_id", category_id)
            .eq("month", month)
            .limit(1)
            .execute()
            .data
            or []
        )

        if existing_rows:
            existing_id = existing_rows[0]["id"]
            (
                client.table("budgets")
                .update({"budget_amount": budget_amount})
                .eq("id", existing_id)
                .execute()
            )
            return existing_id

        inserted = (
            client.table("budgets")
            .insert({
                "category_id": category_id,
                "month": month,
                "budget_amount": budget_amount,
            })
            .execute()
            .data
            or []
        )

        if not inserted:
            raise RuntimeError("Failed to create budget.")

        return inserted[0]["id"]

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

    if is_supabase_mode():
        client = get_active_supabase_client()
        budget_rows = (
            client.table("budgets")
            .select("id, category_id, month, budget_amount")
            .eq("month", month)
            .execute()
            .data
            or []
        )

        if not budget_rows:
            return []

        categories_map = get_user_categories_map(client)
        start_date, end_date = month_bounds(month)

        expense_rows = (
            client.table("transactions")
            .select("category_id, amount")
            .eq("transaction_type", "expense")
            .gte("transaction_date", start_date)
            .lte("transaction_date", end_date)
            .execute()
            .data
            or []
        )

        spending_by_category = {}
        for tx in expense_rows:
            cat_id = tx["category_id"]
            spending_by_category[cat_id] = (
                spending_by_category.get(cat_id, 0.0)
                + float(tx["amount"])
            )

        results = []
        for row in budget_rows:
            cat_id = row["category_id"]
            cat_name = categories_map.get(cat_id, {}).get("name", "Unknown")
            budget_amount = float(row["budget_amount"])
            actual_spending = float(spending_by_category.get(cat_id, 0.0))

            results.append({
                "id": row["id"],
                "category_id": cat_id,
                "category": cat_name,
                "month": row["month"],
                "budget_amount": budget_amount,
                "actual_spending": actual_spending,
                "remaining_amount": budget_amount - actual_spending,
            })

        results.sort(key=lambda item: item["category"])
        return results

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

    budget_id = int(budget_id)

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("budgets")
            .select("id, category_id, month, budget_amount")
            .eq("id", budget_id)
            .limit(1)
            .execute()
            .data
            or []
        )

        if not rows:
            return None

        row = rows[0]
        categories_map = get_user_categories_map(client)
        cat_name = categories_map.get(row["category_id"], {}).get("name", "Unknown")

        return {
            "id": row["id"],
            "category_id": row["category_id"],
            "category": cat_name,
            "month": row["month"],
            "budget_amount": float(row["budget_amount"]),
        }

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
        (budget_id,)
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

    if is_supabase_mode():
        client = get_active_supabase_client()
        (
            client.table("budgets")
            .delete()
            .eq("id", budget_id)
            .execute()
        )
        return True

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