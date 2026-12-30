from datetime import date
from math import ceil, isfinite

from database.db import (
    execute_query,
    fetch_all,
    fetch_one,
)
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)


def _normalize_goal(row):
    if row is None:
        return None
    goal = dict(row)
    goal["target_amount"] = float(goal["target_amount"])
    goal["current_amount"] = float(goal["current_amount"])
    return goal


# ============================================
# VALIDATION
# ============================================

def validate_amount(amount, field_name="Amount"):
    """Validate a positive financial amount."""

    try:
        amount = float(amount)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a valid number.")

    if not isfinite(amount) or amount <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")

    return round(amount, 2)


def validate_target_date(target_date):
    """Validate an optional YYYY-MM-DD target date."""

    if target_date in (None, ""):
        return None

    try:
        parsed = date.fromisoformat(str(target_date))
    except (TypeError, ValueError):
        raise ValueError("Target date must use YYYY-MM-DD format.")

    return parsed.isoformat()


# ============================================
# CREATE SAVINGS GOAL
# ============================================

def create_savings_goal(
    goal_name,
    target_amount,
    target_date=None,
    current_amount=0,
):
    """Create a new savings goal."""

    goal_name = str(goal_name or "").strip()

    if not goal_name:
        raise ValueError("Goal name cannot be empty.")

    target_amount = validate_amount(target_amount, "Target amount")

    try:
        current_amount = float(current_amount)
    except (TypeError, ValueError):
        raise ValueError("Current amount must be a valid number.")

    if not isfinite(current_amount) or current_amount < 0:
        raise ValueError("Current amount cannot be negative or invalid.")

    current_amount = round(current_amount, 2)
    target_date = validate_target_date(target_date)

    status = "completed" if current_amount >= target_amount else "active"

    if is_supabase_mode():
        client = get_active_supabase_client()
        response = (
            client.table("savings_goals")
            .insert(
                {
                    "goal_name": goal_name,
                    "target_amount": target_amount,
                    "current_amount": current_amount,
                    "target_date": target_date,
                    "status": status,
                }
            )
            .execute()
        )
        return response.data[0]["id"]

    return execute_query(
        """
        INSERT INTO savings_goals (
            goal_name,
            target_amount,
            current_amount,
            target_date,
            status
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (goal_name, target_amount, current_amount, target_date, status),
    )


# ============================================
# GET ALL SAVINGS GOALS
# ============================================

def get_savings_goals(status=None):
    """Retrieve all goals, optionally filtered by status."""

    if status is not None:
        status = str(status).strip().lower()
        if status not in ("active", "completed", "cancelled"):
            raise ValueError("Invalid savings goal status.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        query = client.table("savings_goals").select("*")
        if status is not None:
            query = query.eq("status", status)
        rows = (
            query.order("created_at", desc=True)
            .order("id", desc=True)
            .execute()
            .data
            or []
        )
        return [_normalize_goal(row) for row in rows]

    query = """
        SELECT *
        FROM savings_goals
    """
    parameters = ()

    if status is not None:
        query += " WHERE status = ?"
        parameters = (status,)

    query += " ORDER BY created_at DESC, id DESC"

    return fetch_all(query, parameters)


# ============================================
# GET ONE SAVINGS GOAL
# ============================================

def get_savings_goal(goal_id):
    """Retrieve a goal by its ID."""

    goal_id = int(goal_id)

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("savings_goals")
            .select("*")
            .eq("id", goal_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        return _normalize_goal(rows[0]) if rows else None

    return fetch_one(
        """
        SELECT *
        FROM savings_goals
        WHERE id = ?
        """,
        (goal_id,),
    )


# ============================================
# ADD MONEY TO A SAVINGS GOAL
# ============================================

def add_savings(goal_id, amount):
    """Add money to an existing savings goal."""

    goal_id = int(goal_id)
    amount = validate_amount(amount, "Savings contribution")

    goal = get_savings_goal(goal_id)

    if goal is None:
        raise ValueError("Savings goal not found.")

    if goal["status"] == "cancelled":
        raise ValueError("Cannot add savings to a cancelled goal.")

    new_amount = round(goal["current_amount"] + amount, 2)
    new_status = "completed" if new_amount >= goal["target_amount"] else "active"

    if is_supabase_mode():
        client = get_active_supabase_client()
        client.table("savings_goals").update(
            {
                "current_amount": new_amount,
                "status": new_status,
            }
        ).eq("id", goal_id).execute()
        return get_savings_goal(goal_id)

    execute_query(
        """
        UPDATE savings_goals
        SET
            current_amount = ?,
            status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (new_amount, new_status, goal_id),
    )

    return get_savings_goal(goal_id)


# ============================================
# UPDATE GOAL DETAILS
# ============================================

def update_savings_goal(
    goal_id,
    goal_name=None,
    target_amount=None,
    target_date=None,
):
    """Update a goal's name, target amount or target date."""

    goal_id = int(goal_id)
    goal = get_savings_goal(goal_id)

    if goal is None:
        raise ValueError("Savings goal not found.")

    if goal["status"] == "cancelled":
        raise ValueError("Cannot update a cancelled goal.")

    new_name = (
        goal["goal_name"]
        if goal_name is None
        else str(goal_name).strip()
    )

    if not new_name:
        raise ValueError("Goal name cannot be empty.")

    new_target = (
        goal["target_amount"]
        if target_amount is None
        else validate_amount(target_amount, "Target amount")
    )

    new_date = (
        goal["target_date"]
        if target_date is None
        else validate_target_date(target_date)
    )

    new_status = (
        "completed" if goal["current_amount"] >= new_target else "active"
    )

    if is_supabase_mode():
        client = get_active_supabase_client()
        client.table("savings_goals").update(
            {
                "goal_name": new_name,
                "target_amount": new_target,
                "target_date": new_date,
                "status": new_status,
            }
        ).eq("id", goal_id).execute()
        return get_savings_goal(goal_id)

    execute_query(
        """
        UPDATE savings_goals
        SET
            goal_name = ?,
            target_amount = ?,
            target_date = ?,
            status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (new_name, new_target, new_date, new_status, goal_id),
    )

    return get_savings_goal(goal_id)


# ============================================
# DELETE SAVINGS GOAL
# ============================================

def delete_savings_goal(goal_id):
    """Delete an existing savings goal."""

    goal_id = int(goal_id)
    goal = get_savings_goal(goal_id)

    if goal is None:
        raise ValueError("Savings goal not found.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        client.table("savings_goals").delete().eq("id", goal_id).execute()
        return True

    execute_query(
        """
        DELETE FROM savings_goals
        WHERE id = ?
        """,
        (goal_id,),
    )

    return True


# ============================================
# CALCULATE GOAL PROGRESS
# ============================================

def calculate_goal_progress(goal_id, as_of=None):
    """
    Calculate savings progress and deadline information.
    """

    goal = get_savings_goal(goal_id)

    if goal is None:
        raise ValueError("Savings goal not found.")

    today = date.today() if as_of is None else as_of

    if isinstance(today, str):
        try:
            today = date.fromisoformat(today)
        except ValueError:
            raise ValueError("as_of must use YYYY-MM-DD format.")

    if not isinstance(today, date):
        raise ValueError("as_of must be a valid date.")

    target = float(goal["target_amount"])
    saved = float(goal["current_amount"])
    remaining = max(0.0, target - saved)
    percentage = min((saved / target) * 100, 100)

    days_remaining = None
    deadline_status = "no_deadline"
    daily_required = None
    weekly_required = None
    monthly_required = None

    if goal["status"] == "cancelled":
        deadline_status = "cancelled"
    elif saved >= target or goal["status"] == "completed":
        deadline_status = "completed"
    elif goal["target_date"]:
        deadline = date.fromisoformat(goal["target_date"])
        days_remaining = (deadline - today).days

        if days_remaining < 0:
            deadline_status = "overdue"
        elif days_remaining == 0:
            deadline_status = "due_today"
            daily_required = ceil(remaining)
            weekly_required = ceil(remaining)
            monthly_required = ceil(remaining)
        else:
            deadline_status = "upcoming"
            daily_required = ceil(remaining / days_remaining)
            weekly_required = ceil(remaining / (days_remaining / 7))
            months_remaining = max(1, ceil(days_remaining / 30.4375))
            monthly_required = ceil(remaining / months_remaining)

    return {
        "goal_id": goal["id"],
        "goal_name": goal["goal_name"],
        "target_amount": target,
        "current_amount": saved,
        "remaining_amount": remaining,
        "progress_percentage": round(percentage, 2),
        "target_date": goal["target_date"],
        "status": goal["status"],
        "deadline_status": deadline_status,
        "days_remaining": days_remaining,
        "daily_required": daily_required,
        "weekly_required": weekly_required,
        "monthly_required": monthly_required,
        "calculated_as_of": today.isoformat(),
    }