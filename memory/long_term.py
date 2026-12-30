"""
FinanceAI Long-Term Memory.

Stores useful information across conversations
using Supabase PostgreSQL (under RLS) when logged in,
or SQLite during local offline unit tests.
"""

import json
import re
from datetime import datetime, timezone

from database.db import execute_query, fetch_all, fetch_one
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)


def _parse_metadata(raw_metadata):
    if not raw_metadata:
        return {}
    if isinstance(raw_metadata, dict):
        return raw_metadata
    return json.loads(raw_metadata)


def initialize_long_term_memory():
    """Create the long-term memory table if using SQLite."""

    if is_supabase_mode():
        return

    execute_query("""
        CREATE TABLE IF NOT EXISTS long_term_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_key TEXT NOT NULL UNIQUE,
            memory_value TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'general',
            metadata TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)


def save_memory(
    memory_key: str,
    memory_value: str,
    category: str = "general",
    metadata: dict | None = None,
):
    """Save or update a long-term memory."""

    if not memory_key or not memory_key.strip():
        raise ValueError("Memory key cannot be empty.")

    if not memory_value or not memory_value.strip():
        raise ValueError("Memory value cannot be empty.")

    if not category or not category.strip():
        raise ValueError("Memory category cannot be empty.")

    now = datetime.now(timezone.utc).isoformat()
    metadata_json = json.dumps(metadata) if metadata is not None else None

    if is_supabase_mode():
        client = get_active_supabase_client()
        existing = (
            client.table("long_term_memory")
            .select("id")
            .eq("memory_key", memory_key)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            memory_id = existing[0]["id"]
            client.table("long_term_memory").update(
                {
                    "memory_value": memory_value,
                    "category": category,
                    "metadata": metadata_json,
                    "updated_at": now,
                }
            ).eq("id", memory_id).execute()
            return memory_id

        response = (
            client.table("long_term_memory")
            .insert(
                {
                    "memory_key": memory_key,
                    "memory_value": memory_value,
                    "category": category,
                    "metadata": metadata_json,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            .execute()
        )
        return response.data[0]["id"]

    existing = fetch_one(
        "SELECT id FROM long_term_memory WHERE memory_key = ?",
        (memory_key,),
    )

    if existing:
        execute_query(
            """
            UPDATE long_term_memory
            SET memory_value = ?,
                category = ?,
                metadata = ?,
                updated_at = ?
            WHERE memory_key = ?
            """,
            (memory_value, category, metadata_json, now, memory_key),
        )
        return existing["id"]

    execute_query(
        """
        INSERT INTO long_term_memory (
            memory_key,
            memory_value,
            category,
            metadata,
            created_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (memory_key, memory_value, category, metadata_json, now, now),
    )

    result = fetch_one(
        "SELECT id FROM long_term_memory WHERE memory_key = ?",
        (memory_key,),
    )

    return result["id"]


def get_memory(memory_key: str):
    """Retrieve one memory by its key."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("long_term_memory")
            .select("*")
            .eq("memory_key", memory_key)
            .limit(1)
            .execute()
            .data
            or []
        )
        row = rows[0] if rows else None
    else:
        row = fetch_one(
            """
            SELECT *
            FROM long_term_memory
            WHERE memory_key = ?
            """,
            (memory_key,),
        )

    if not row:
        return None

    memory = dict(row)
    memory["metadata"] = _parse_metadata(memory.get("metadata"))
    return memory


def search_memories(
    query: str = "",
    category: str | None = None,
    limit: int = 20,
) -> list:
    """
    Search long-term memories using keyword matching
    and rank results by relevance.
    """

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        req = client.table("long_term_memory").select("*")
        if category:
            req = req.eq("category", category)
        rows = req.order("updated_at", desc=True).execute().data or []
    else:
        sql = "SELECT * FROM long_term_memory"
        parameters = []
        if category:
            sql += " WHERE category = ?"
            parameters.append(category)
        sql += " ORDER BY updated_at DESC"
        rows = fetch_all(sql, tuple(parameters))

    memories = []

    stop_words = {
        "a", "an", "the", "is", "am", "are", "was", "were",
        "i", "my", "me", "you", "your", "we", "our",
        "how", "what", "when", "where", "why", "which",
        "do", "does", "did", "can", "could", "should",
        "would", "will", "shall", "to", "of", "in", "on",
        "at", "for", "from", "with", "and", "or", "but",
        "about", "please", "tell", "show", "much", "many",
    }

    def tokenize(value):
        words = re.findall(r"[a-z0-9]+", str(value).lower())
        return {
            word for word in words
            if len(word) > 1 and word not in stop_words
        }

    query_words = tokenize(query)

    for row in rows:
        memory = dict(row)
        memory["metadata"] = _parse_metadata(memory.get("metadata"))

        memory_words = (
            tokenize(memory.get("memory_key", ""))
            | tokenize(memory.get("memory_value", ""))
            | tokenize(memory.get("category", ""))
        )

        if not query_words:
            memory["_relevance_score"] = 0
            memories.append(memory)
            continue

        matched_words = query_words.intersection(memory_words)
        if matched_words:
            memory["_relevance_score"] = len(matched_words)
            memories.append(memory)

    memories.sort(
        key=lambda item: (
            item["_relevance_score"],
            item.get("updated_at", ""),
        ),
        reverse=True,
    )

    for memory in memories:
        memory.pop("_relevance_score", None)

    return memories[:limit]


def delete_memory(memory_key: str) -> bool:
    """Delete one long-term memory using its unique key."""

    if not memory_key or not memory_key.strip():
        raise ValueError("Memory key cannot be empty.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        existing = (
            client.table("long_term_memory")
            .select("id")
            .eq("memory_key", memory_key)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not existing:
            return False
        client.table("long_term_memory").delete().eq(
            "memory_key", memory_key
        ).execute()
        return True

    existing = fetch_one(
        "SELECT id FROM long_term_memory WHERE memory_key = ?",
        (memory_key,),
    )

    if not existing:
        return False

    execute_query(
        "DELETE FROM long_term_memory WHERE memory_key = ?",
        (memory_key,),
    )

    return True