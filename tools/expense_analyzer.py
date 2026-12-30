from datetime import date

from database.db import fetch_all, fetch_one
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)
from database.supabase_helpers import (
    get_user_categories_map,
    month_bounds,
)


# --------------------------------------------------
# 1. VALIDATION
# --------------------------------------------------

def validate_month(month):
    """Validate a month in YYYY-MM format."""

    if not isinstance(month, str):
        raise ValueError("Month must use YYYY-MM format.")

    try:
        parsed = date.fromisoformat(month + "-01")
    except ValueError:
        raise ValueError("Month must use YYYY-MM format.")

    if parsed.strftime("%Y-%m") != month:
        raise ValueError("Month must use YYYY-MM format.")

    return month


def validate_month_count(months):
    """Validate the number of months for trend analysis."""

    if isinstance(months, bool) or not isinstance(months, int):
        raise ValueError("Months must be a positive integer.")

    if months < 1 or months > 120:
        raise ValueError("Months must be between 1 and 120.")

    return months


# --------------------------------------------------
# 2. MONTHLY FINANCIAL SUMMARY
# --------------------------------------------------

def get_monthly_summary(month=None):
    """
    Calculate monthly income, expenses, balance,
    and transaction counts.
    """

    if month is None:
        month = date.today().strftime("%Y-%m")
    else:
        month = validate_month(month)

    if is_supabase_mode():
        client = get_active_supabase_client()
        start_date, end_date = month_bounds(month)
        rows = (
            client.table("transactions")
            .select("transaction_type, amount")
            .gte("transaction_date", start_date)
            .lte("transaction_date", end_date)
            .execute()
            .data
            or []
        )

        income_rows = [r for r in rows if r["transaction_type"] == "income"]
        expense_rows = [r for r in rows if r["transaction_type"] == "expense"]

        income = round(sum(float(r["amount"]) for r in income_rows), 2)
        expenses = round(sum(float(r["amount"]) for r in expense_rows), 2)
        income_count = len(income_rows)
        expense_count = len(expense_rows)
        total_transactions = len(rows)
    else:
        result = fetch_one(
            """
            SELECT
                COALESCE(SUM(
                    CASE WHEN transaction_type = 'income'
                    THEN amount ELSE 0 END
                ), 0) AS total_income,

                COALESCE(SUM(
                    CASE WHEN transaction_type = 'expense'
                    THEN amount ELSE 0 END
                ), 0) AS total_expenses,

                COUNT(*) AS total_transactions,

                SUM(
                    CASE WHEN transaction_type = 'income'
                    THEN 1 ELSE 0 END
                ) AS income_count,

                SUM(
                    CASE WHEN transaction_type = 'expense'
                    THEN 1 ELSE 0 END
                ) AS expense_count

            FROM transactions
            WHERE substr(transaction_date, 1, 7) = ?
            """,
            (month,),
        )

        income = float(result["total_income"] or 0)
        expenses = float(result["total_expenses"] or 0)
        total_transactions = result["total_transactions"] or 0
        income_count = result["income_count"] or 0
        expense_count = result["expense_count"] or 0

    return {
        "month": month,
        "total_income": income,
        "total_expenses": expenses,
        "balance": round(income - expenses, 2),
        "total_transactions": total_transactions,
        "income_count": income_count,
        "expense_count": expense_count,
        "savings_rate": (
            round(((income - expenses) / income) * 100, 2)
            if income > 0
            else 0
        ),
    }


# --------------------------------------------------
# 3. CATEGORY-WISE EXPENSE ANALYSIS
# --------------------------------------------------

def get_category_spending(month=None):
    """
    Return expense totals grouped by category.

    If month is None, analyze all recorded months.
    """

    if is_supabase_mode():
        client = get_active_supabase_client()
        categories_map = get_user_categories_map(client)

        query = (
            client.table("transactions")
            .select("category_id, amount")
            .eq("transaction_type", "expense")
        )

        if month is not None:
            month = validate_month(month)
            start_date, end_date = month_bounds(month)
            query = query.gte("transaction_date", start_date).lte(
                "transaction_date", end_date
            )

        rows = query.execute().data or []

        grouped = {}
        for row in rows:
            cid = row["category_id"]
            if cid not in grouped:
                grouped[cid] = {
                    "category_id": cid,
                    "category": categories_map.get(cid, {}).get(
                        "name", "Unknown"
                    ),
                    "total_spending": 0.0,
                    "transaction_count": 0,
                }
            grouped[cid]["total_spending"] += float(row["amount"])
            grouped[cid]["transaction_count"] += 1

        results = list(grouped.values())
        for item in results:
            item["total_spending"] = round(item["total_spending"], 2)

        results.sort(key=lambda item: item["total_spending"], reverse=True)
        return results

    parameters = ()

    query = """
        SELECT
            c.id AS category_id,
            c.name AS category,
            SUM(t.amount) AS total_spending,
            COUNT(t.id) AS transaction_count
        FROM transactions t
        JOIN categories c
            ON t.category_id = c.id
        WHERE t.transaction_type = 'expense'
    """

    if month is not None:
        month = validate_month(month)
        query += " AND substr(t.transaction_date, 1, 7) = ?"
        parameters = (month,)

    query += """
        GROUP BY c.id, c.name
        ORDER BY total_spending DESC
    """

    return fetch_all(query, parameters)


# --------------------------------------------------
# 4. TOP EXPENSE CATEGORIES
# --------------------------------------------------

def get_top_expense_categories(month=None, limit=5):
    """Return the highest-spending expense categories."""

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    if month is not None:
        month = validate_month(month)

    if is_supabase_mode():
        categories = get_category_spending(month)[:limit]
        return [
            {
                "category": item["category"],
                "total_spending": item["total_spending"],
                "transaction_count": item["transaction_count"],
            }
            for item in categories
        ]

    parameters = ()
    query = """
        SELECT
            c.name AS category,
            SUM(t.amount) AS total_spending,
            COUNT(t.id) AS transaction_count
        FROM transactions t
        JOIN categories c
            ON t.category_id = c.id
        WHERE t.transaction_type = 'expense'
    """

    if month is not None:
        query += " AND substr(t.transaction_date, 1, 7) = ?"
        parameters = (month,)

    query += """
        GROUP BY c.id, c.name
        ORDER BY total_spending DESC
        LIMIT ?
    """

    return fetch_all(query, parameters + (limit,))


# --------------------------------------------------
# 5. MONTHLY EXPENSE TRENDS
# --------------------------------------------------

def get_monthly_trends(months=6):
    """
    Return income and expense totals for the last
    specified number of calendar months.

    Months with no transactions are included as zero.
    """

    months = validate_month_count(months)

    today = date.today()
    year = today.year
    month = today.month

    total_months = year * 12 + (month - 1) - (months - 1)
    start_year, start_month_index = divmod(total_months, 12)
    start_date = f"{start_year:04d}-{start_month_index + 1:02d}-01"
    end_date = (
        date(year + 1, 1, 1).isoformat()
        if month == 12
        else date(year, month + 1, 1).isoformat()
    )

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("transactions")
            .select("transaction_date, transaction_type, amount")
            .gte("transaction_date", start_date)
            .lt("transaction_date", end_date)
            .execute()
            .data
            or []
        )

        recorded = {}
        for row in rows:
            month_key = str(row["transaction_date"])[:7]
            if month_key not in recorded:
                recorded[month_key] = {"income": 0.0, "expenses": 0.0}
            if row["transaction_type"] == "income":
                recorded[month_key]["income"] += float(row["amount"])
            elif row["transaction_type"] == "expense":
                recorded[month_key]["expenses"] += float(row["amount"])
    else:
        sql_rows = fetch_all(
            """
            SELECT
                substr(transaction_date, 1, 7) AS month,
                SUM(
                    CASE WHEN transaction_type = 'income'
                    THEN amount ELSE 0 END
                ) AS income,
                SUM(
                    CASE WHEN transaction_type = 'expense'
                    THEN amount ELSE 0 END
                ) AS expenses
            FROM transactions
            WHERE transaction_date >= ?
              AND transaction_date < ?
            GROUP BY substr(transaction_date, 1, 7)
            ORDER BY month
            """,
            (start_date, end_date),
        )
        recorded = {row["month"]: row for row in sql_rows}

    trends = []

    for offset in range(months - 1, -1, -1):
        current_total = year * 12 + (month - 1) - offset
        current_year, current_month_index = divmod(current_total, 12)
        month_key = f"{current_year:04d}-{current_month_index + 1:02d}"

        row = recorded.get(month_key, {})
        income = round(float(row.get("income") or 0), 2)
        expenses = round(float(row.get("expenses") or 0), 2)

        trends.append(
            {
                "month": month_key,
                "income": income,
                "expenses": expenses,
                "balance": round(income - expenses, 2),
            }
        )

    return trends


# --------------------------------------------------
# 6. AVERAGE MONTHLY EXPENSES
# --------------------------------------------------

def get_average_monthly_expenses(months=6):
    """
    Calculate average monthly expenses across the
    requested calendar-month period, including months
    with zero expenses.
    """

    months = validate_month_count(months)
    trends = get_monthly_trends(months)

    total_expenses = round(sum(row["expenses"] for row in trends), 2)

    return {
        "months_analyzed": months,
        "total_expenses": total_expenses,
        "average_monthly_expenses": round(total_expenses / months, 2),
    }


# --------------------------------------------------
# 7. AUTOMATIC FINANCIAL INSIGHTS
# --------------------------------------------------

def get_financial_insights(month=None):
    """
    Generate rule-based financial insights.
    These findings can later be passed to the AI assistant
    for deeper AI-powered recommendations.
    """

    summary = get_monthly_summary(month)
    categories = get_category_spending(summary["month"])

    insights = []

    income = summary["total_income"]
    expenses = summary["total_expenses"]
    balance = summary["balance"]

    if income == 0 and expenses == 0:
        insights.append(
            "No income or expenses have been recorded for this month."
        )
    elif income == 0 and expenses > 0:
        insights.append(
            "Expenses have been recorded, but no income is recorded "
            "for this month."
        )
    elif expenses > income:
        insights.append(
            "Warning: Your expenses exceed your income this month."
        )
    elif expenses == income and income > 0:
        insights.append(
            "Your income and expenses are equal. You have no remaining balance."
        )
    elif balance > 0:
        insights.append(
            f"You have a positive balance of Rs. {balance:,.2f}."
        )

    if income > 0:
        rate = summary["savings_rate"]
        if rate < 10:
            insights.append(
                "Your savings rate is below 10%. Review your spending."
            )
        elif rate >= 20:
            insights.append(
                "Your savings rate is 20% or higher. Good progress!"
            )
        else:
            insights.append(
                "Your savings rate is between 10% and 20%."
            )

    if categories:
        highest = categories[0]
        insights.append(
            f"Your highest expense category is "
            f"{highest['category']} with spending of "
            f"Rs. {highest['total_spending']:,.2f}."
        )

    return {
        "month": summary["month"],
        "summary": summary,
        "category_spending": categories,
        "insights": insights,
    }