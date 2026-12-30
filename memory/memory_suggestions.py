import re
from datetime import datetime, timezone

from database.db import get_connection
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)
from memory.long_term import save_memory


def extract_memory_candidates(user_message: str) -> list[dict]:
    """
    Detect potentially useful memories from a user's message.
    This function only suggests memories; it does not save them.
    """
    if not user_message or not user_message.strip():
        return []

    text = user_message.strip()
    lower_text = text.lower()

    sensitive_patterns = [
        r"\bpassword\b",
        r"\bpin\b",
        r"\botp\b",
        r"\bcvv\b",
        r"\bcredit card number\b",
        r"\bdebit card number\b",
        r"\bbank account number\b",
        r"\bapi key\b",
        r"\bsecret key\b",
    ]

    if any(re.search(pattern, lower_text) for pattern in sensitive_patterns):
        return []

    candidates = []

    income_pattern = (
        r"(?:my\s+)?(?:monthly\s+income|monthly\s+salary)"
        r"\s+(?:is|equals|=)\s+(.+)"
    )

    if re.search(income_pattern, text, re.IGNORECASE):
        candidates.append({
            "memory_key": "monthly_income",
            "memory_value": text,
            "category": "income",
        })
    elif re.search(r"\bI\s+earn\b|\bmy\s+salary\s+is\b", text, re.IGNORECASE):
        candidates.append({
            "memory_key": "monthly_income",
            "memory_value": text,
            "category": "income",
        })

    if (
        re.search(r"\b(save|saving)\b", lower_text)
        and re.search(r"\b(monthly|every month|per month|each month)\b", lower_text)
    ):
        candidates.append({
            "memory_key": "monthly_savings_target",
            "memory_value": text,
            "category": "savings",
        })
    elif re.search(
        r"\b(my goal is|my financial goal is|I want to buy|"
        r"I want to save for|I am saving for)\b",
        text,
        re.IGNORECASE,
    ):
        candidates.append({
            "memory_key": "financial_goal",
            "memory_value": text,
            "category": "goals",
        })

    if re.search(r"\bI prefer\b|\bI like\b|\bI usually prefer\b", text, re.IGNORECASE):
        candidates.append({
            "memory_key": "financial_preference",
            "memory_value": text,
            "category": "preferences",
        })

    return candidates


def create_memory_suggestion(
    memory_key: str,
    memory_value: str,
    category: str = "general",
    source_session_id: str | None = None,
    source_message: str | None = None,
) -> int | None:
    """Create a pending suggestion without saving it as long-term memory."""

    if not memory_key.strip() or not memory_value.strip():
        return None

    now = datetime.now(timezone.utc).isoformat()

    if is_supabase_mode():
        client = get_active_supabase_client()
        existing = (
            client.table("memory_suggestions")
            .select("id")
            .eq("memory_key", memory_key)
            .eq("memory_value", memory_value)
            .eq("status", "pending")
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            return existing[0]["id"]

        response = (
            client.table("memory_suggestions")
            .insert(
                {
                    "memory_key": memory_key,
                    "memory_value": memory_value,
                    "category": category,
                    "source_session_id": source_session_id,
                    "source_message": source_message,
                    "status": "pending",
                    "created_at": now,
                }
            )
            .execute()
        )
        return response.data[0]["id"]

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id
            FROM memory_suggestions
            WHERE memory_key = ?
              AND memory_value = ?
              AND status = 'pending'
            LIMIT 1
            """,
            (memory_key, memory_value),
        )
        existing = cursor.fetchone()
        if existing:
            return existing[0]

        cursor.execute(
            """
            INSERT INTO memory_suggestions (
                memory_key,
                memory_value,
                category,
                source_session_id,
                source_message,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                memory_key,
                memory_value,
                category,
                source_session_id,
                source_message,
                now,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def suggest_memories_from_message(
    user_message: str,
    session_id: str | None = None,
) -> int:
    """Extract candidates and place them in the pending suggestions queue."""

    candidates = extract_memory_candidates(user_message)
    created_count = 0

    for candidate in candidates:
        suggestion_id = create_memory_suggestion(
            memory_key=candidate["memory_key"],
            memory_value=candidate["memory_value"],
            category=candidate["category"],
            source_session_id=session_id,
            source_message=user_message,
        )
        if suggestion_id is not None:
            created_count += 1

    return created_count


def get_pending_memory_suggestions() -> list[dict]:
    """Return all suggestions waiting for user approval."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        return (
            client.table("memory_suggestions")
            .select("*")
            .eq("status", "pending")
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT *
            FROM memory_suggestions
            WHERE status = 'pending'
            ORDER BY created_at DESC
            """
        )
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description]
        return [dict(zip(columns, row)) for row in rows]
    finally:
        connection.close()


def approve_memory_suggestion(suggestion_id: int) -> bool:
    """Save an approved suggestion into long-term memory."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("memory_suggestions")
            .select("memory_key, memory_value, category")
            .eq("id", int(suggestion_id))
            .eq("status", "pending")
            .limit(1)
            .execute()
            .data
            or []
        )
        if not rows:
            return False

        suggestion = rows[0]
        save_memory(
            memory_key=suggestion["memory_key"],
            memory_value=suggestion["memory_value"],
            category=suggestion["category"],
            metadata={
                "source": "user_approved",
                "suggestion_id": int(suggestion_id),
            },
        )
        client.table("memory_suggestions").update(
            {"status": "approved"}
        ).eq("id", int(suggestion_id)).execute()
        return True

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT memory_key, memory_value, category
            FROM memory_suggestions
            WHERE id = ? AND status = 'pending'
            """,
            (suggestion_id,),
        )
        suggestion = cursor.fetchone()
        if not suggestion:
            return False

        memory_key, memory_value, category = suggestion
        save_memory(
            memory_key=memory_key,
            memory_value=memory_value,
            category=category,
            metadata={
                "source": "user_approved",
                "suggestion_id": suggestion_id,
            },
        )
        cursor.execute(
            """
            UPDATE memory_suggestions
            SET status = 'approved'
            WHERE id = ?
            """,
            (suggestion_id,),
        )
        connection.commit()
        return True
    finally:
        connection.close()


def reject_memory_suggestion(suggestion_id: int) -> bool:
    """Reject a pending suggestion without saving it."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("memory_suggestions")
            .select("id")
            .eq("id", int(suggestion_id))
            .eq("status", "pending")
            .limit(1)
            .execute()
            .data
            or []
        )
        if not rows:
            return False

        client.table("memory_suggestions").update(
            {"status": "rejected"}
        ).eq("id", int(suggestion_id)).execute()
        return True

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE memory_suggestions
            SET status = 'rejected'
            WHERE id = ? AND status = 'pending'
            """,
            (suggestion_id,),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()