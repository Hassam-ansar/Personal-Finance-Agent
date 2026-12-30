from datetime import date
from math import isfinite

from database.db import (
    execute_query,
    fetch_all,
    fetch_one,
)
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)
from database.supabase_helpers import get_user_categories_map


# ============================================
# VALIDATION FUNCTIONS
# ============================================

def validate_amount(amount):
    """Validate a financial transaction amount."""

    try:
        amount = float(amount)
    except (TypeError, ValueError):
        raise ValueError("Amount must be a valid number.")

    if not isfinite(amount) or amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    return round(amount, 2)


def validate_transaction_type(transaction_type):
    """Allow only income or expense transactions."""

    transaction_type = str(transaction_type).strip().lower()

    if transaction_type not in ("income", "expense"):
        raise ValueError(
            "Transaction type must be income or expense."
        )

    return transaction_type


def validate_date(transaction_date):
    """Validate an ISO-format transaction date."""

    try:
        parsed_date = date.fromisoformat(
            str(transaction_date)
        )
    except (TypeError, ValueError):
        raise ValueError(
            "Date must use YYYY-MM-DD format."
        )

    return parsed_date.isoformat()


def validate_category(category_id, transaction_type):
    """Check that a category exists and matches the type."""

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
            (category_id,),
        )

    if category is None:
        raise ValueError("Selected category does not exist.")

    if category["category_type"] != transaction_type:
        raise ValueError(
            f"Category '{category['name']}' "
            f"cannot be used for {transaction_type}."
        )

    return category_id


# ============================================
# CREATE TRANSACTION
# ============================================

def add_transaction(
    transaction_type,
    category_id,
    amount,
    transaction_date,
    description="",
    payment_method="Cash",
):
    """
    Add a new income or expense transaction.

    Returns the newly created transaction ID.
    """

    transaction_type = validate_transaction_type(
        transaction_type
    )

    amount = validate_amount(amount)

    category_id = validate_category(
        category_id,
        transaction_type,
    )

    transaction_date = validate_date(
        transaction_date
    )

    description = str(description or "").strip()

    payment_method = str(
        payment_method or "Cash"
    ).strip()

    if not payment_method:
        payment_method = "Cash"

    if is_supabase_mode():
        client = get_active_supabase_client()
        # user_id is automatically populated by PostgreSQL DEFAULT auth.uid()
        # and verified by the RLS INSERT policy.
        response = (
            client.table("transactions")
            .insert(
                {
                    "transaction_type": transaction_type,
                    "category_id": category_id,
                    "amount": amount,
                    "description": description,
                    "transaction_date": transaction_date,
                    "payment_method": payment_method,
                }
            )
            .execute()
        )
        return response.data[0]["id"]

    transaction_id = execute_query(
        """
        INSERT INTO transactions (
            transaction_type,
            category_id,
            amount,
            description,
            transaction_date,
            payment_method
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            transaction_type,
            category_id,
            amount,
            description,
            transaction_date,
            payment_method,
        ),
    )

    return transaction_id


# ============================================
# GET ALL TRANSACTIONS
# ============================================

def get_transactions(
    transaction_type=None,
    start_date=None,
    end_date=None,
    category_id=None,
):
    """Retrieve transactions with optional filters."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        categories_map = get_user_categories_map(client)

        query = client.table("transactions").select(
            "id, transaction_type, category_id, amount, description, "
            "transaction_date, payment_method, created_at, updated_at"
        )

        if transaction_type is not None:
            transaction_type = validate_transaction_type(
                transaction_type
            )
            query = query.eq("transaction_type", transaction_type)

        if start_date is not None:
            start_date = validate_date(start_date)
            query = query.gte("transaction_date", start_date)

        if end_date is not None:
            end_date = validate_date(end_date)
            query = query.lte("transaction_date", end_date)

        if category_id is not None:
            query = query.eq("category_id", int(category_id))

        rows = (
            query.order("transaction_date", desc=True)
            .order("id", desc=True)
            .execute()
            .data
            or []
        )

        return [
            {
                "id": row["id"],
                "transaction_type": row["transaction_type"],
                "category": categories_map.get(
                    row["category_id"], {}
                ).get("name", "Unknown"),
                "category_id": row["category_id"],
                "amount": float(row["amount"]),
                "description": row["description"],
                "transaction_date": row["transaction_date"],
                "payment_method": row["payment_method"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    query = """
        SELECT
            t.id,
            t.transaction_type,
            c.name AS category,
            t.category_id,
            t.amount,
            t.description,
            t.transaction_date,
            t.payment_method,
            t.created_at,
            t.updated_at

        FROM transactions t

        JOIN categories c
            ON t.category_id = c.id

        WHERE 1 = 1
    """

    parameters = []

    if transaction_type is not None:
        transaction_type = validate_transaction_type(
            transaction_type
        )
        query += " AND t.transaction_type = ?"
        parameters.append(transaction_type)

    if start_date is not None:
        start_date = validate_date(start_date)
        query += " AND t.transaction_date >= ?"
        parameters.append(start_date)

    if end_date is not None:
        end_date = validate_date(end_date)
        query += " AND t.transaction_date <= ?"
        parameters.append(end_date)

    if category_id is not None:
        category_id = int(category_id)
        query += " AND t.category_id = ?"
        parameters.append(category_id)

    query += " ORDER BY t.transaction_date DESC, t.id DESC"

    return fetch_all(query, tuple(parameters))


# ============================================
# GET SINGLE TRANSACTION
# ============================================

def get_transaction(transaction_id):
    """Retrieve one transaction using its ID."""

    transaction_id = int(transaction_id)

    if is_supabase_mode():
        client = get_active_supabase_client()
        categories_map = get_user_categories_map(client)
        rows = (
            client.table("transactions")
            .select(
                "id, transaction_type, category_id, amount, "
                "description, transaction_date, payment_method"
            )
            .eq("id", transaction_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not rows:
            return None
        row = rows[0]
        return {
            "id": row["id"],
            "transaction_type": row["transaction_type"],
            "category": categories_map.get(
                row["category_id"], {}
            ).get("name", "Unknown"),
            "category_id": row["category_id"],
            "amount": float(row["amount"]),
            "description": row["description"],
            "transaction_date": row["transaction_date"],
            "payment_method": row["payment_method"],
        }

    return fetch_one(
        """
        SELECT
            t.id,
            t.transaction_type,
            c.name AS category,
            t.category_id,
            t.amount,
            t.description,
            t.transaction_date,
            t.payment_method

        FROM transactions t

        JOIN categories c
            ON t.category_id = c.id

        WHERE t.id = ?
        """,
        (transaction_id,),
    )


# ============================================
# UPDATE TRANSACTION
# ============================================

def update_transaction(
    transaction_id,
    amount=None,
    category_id=None,
    transaction_date=None,
    description=None,
    payment_method=None,
):
    """
    Update an existing transaction.

    Only the supplied fields are changed.
    """

    transaction_id = int(transaction_id)

    existing = get_transaction(transaction_id)

    if existing is None:
        raise ValueError("Transaction not found.")

    new_amount = (
        existing["amount"]
        if amount is None
        else validate_amount(amount)
    )

    new_category_id = (
        existing["category_id"]
        if category_id is None
        else validate_category(
            category_id,
            existing["transaction_type"],
        )
    )

    new_date = (
        existing["transaction_date"]
        if transaction_date is None
        else validate_date(transaction_date)
    )

    new_description = (
        existing["description"]
        if description is None
        else str(description).strip()
    )

    new_payment_method = (
        existing["payment_method"]
        if payment_method is None
        else str(payment_method).strip()
    )

    if not new_payment_method:
        new_payment_method = "Cash"

    if is_supabase_mode():
        client = get_active_supabase_client()
        client.table("transactions").update(
            {
                "amount": new_amount,
                "category_id": new_category_id,
                "transaction_date": new_date,
                "description": new_description,
                "payment_method": new_payment_method,
            }
        ).eq("id", transaction_id).execute()
        return get_transaction(transaction_id)

    execute_query(
        """
        UPDATE transactions

        SET
            amount = ?,
            category_id = ?,
            transaction_date = ?,
            description = ?,
            payment_method = ?,
            updated_at = CURRENT_TIMESTAMP

        WHERE id = ?
        """,
        (
            new_amount,
            new_category_id,
            new_date,
            new_description,
            new_payment_method,
            transaction_id,
        ),
    )

    return get_transaction(transaction_id)


# ============================================
# DELETE TRANSACTION
# ============================================

def delete_transaction(transaction_id):
    """Delete an existing transaction."""

    transaction_id = int(transaction_id)

    existing = get_transaction(transaction_id)

    if existing is None:
        raise ValueError("Transaction not found.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        client.table("transactions").delete().eq(
            "id", transaction_id
        ).execute()
        return True

    execute_query(
        """
        DELETE FROM transactions
        WHERE id = ?
        """,
        (transaction_id,),
    )

    return True


# ============================================
# FINANCIAL SUMMARY
# ============================================

def get_financial_summary(
    start_date=None,
    end_date=None,
):
    """Calculate income, expenses and remaining balance."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        query = client.table("transactions").select(
            "transaction_type, amount"
        )
        if start_date is not None:
            start_date = validate_date(start_date)
            query = query.gte("transaction_date", start_date)
        if end_date is not None:
            end_date = validate_date(end_date)
            query = query.lte("transaction_date", end_date)

        rows = query.execute().data or []
        total_income = round(
            sum(
                float(r["amount"])
                for r in rows
                if r["transaction_type"] == "income"
            ),
            2,
        )
        total_expenses = round(
            sum(
                float(r["amount"])
                for r in rows
                if r["transaction_type"] == "expense"
            ),
            2,
        )
        return {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "balance": round(total_income - total_expenses, 2),
            "total_transactions": len(rows),
        }

    query = """
        SELECT
            COALESCE(
                SUM(
                    CASE
                        WHEN transaction_type = 'income'
                        THEN amount
                        ELSE 0
                    END
                ), 0
            ) AS total_income,

            COALESCE(
                SUM(
                    CASE
                        WHEN transaction_type = 'expense'
                        THEN amount
                        ELSE 0
                    END
                ), 0
            ) AS total_expenses,

            COUNT(*) AS total_transactions

        FROM transactions

        WHERE 1 = 1
    """

    parameters = []

    if start_date is not None:
        start_date = validate_date(start_date)
        query += " AND transaction_date >= ?"
        parameters.append(start_date)

    if end_date is not None:
        end_date = validate_date(end_date)
        query += " AND transaction_date <= ?"
        parameters.append(end_date)

    result = fetch_one(query, tuple(parameters))

    total_income = result["total_income"]
    total_expenses = result["total_expenses"]

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "balance": total_income - total_expenses,
        "total_transactions": result["total_transactions"],
    }