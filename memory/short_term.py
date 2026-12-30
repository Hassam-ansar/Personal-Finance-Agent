"""
FinanceAI Short-Term Memory.

Stores and retrieves recent conversation messages
using Supabase PostgreSQL (under RLS) when logged in,
or SQLite during local offline unit tests.
"""

import json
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


def initialize_memory_tables():
    """Create conversation memory tables if using SQLite."""

    if is_supabase_mode():
        return

    execute_query("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL UNIQUE,
            title TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    execute_query("""
        CREATE TABLE IF NOT EXISTS conversation_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id)
                REFERENCES conversations(session_id)
                ON DELETE CASCADE
        )
    """)


def create_conversation(session_id: str, title: str = "New Conversation"):
    """Create a conversation if it does not already exist."""

    if not session_id or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    now = datetime.now(timezone.utc).isoformat()

    if is_supabase_mode():
        client = get_active_supabase_client()
        existing = (
            client.table("conversations")
            .select("session_id")
            .eq("session_id", session_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            return session_id

        client.table("conversations").insert(
            {
                "session_id": session_id,
                "title": title,
                "created_at": now,
                "updated_at": now,
            }
        ).execute()
        return session_id

    existing = fetch_one(
        "SELECT session_id FROM conversations WHERE session_id = ?",
        (session_id,),
    )

    if existing:
        return session_id

    execute_query(
        """
        INSERT INTO conversations (
            session_id, title, created_at, updated_at
        )
        VALUES (?, ?, ?, ?)
        """,
        (session_id, title, now, now),
    )

    return session_id


def save_message(
    session_id: str,
    role: str,
    content: str,
    metadata: dict | None = None,
):
    """Save one conversation message."""

    if not session_id or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    if role not in ["user", "assistant", "system"]:
        raise ValueError("Invalid message role.")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content cannot be empty.")

    create_conversation(session_id)

    now = datetime.now(timezone.utc).isoformat()
    metadata_json = json.dumps(metadata) if metadata is not None else None

    if is_supabase_mode():
        client = get_active_supabase_client()
        client.table("conversation_messages").insert(
            {
                "session_id": session_id,
                "role": role,
                "content": content,
                "metadata": metadata_json,
                "created_at": now,
            }
        ).execute()
        client.table("conversations").update({"updated_at": now}).eq(
            "session_id", session_id
        ).execute()
        return

    execute_query(
        """
        INSERT INTO conversation_messages (
            session_id, role, content, metadata, created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (session_id, role, content, metadata_json, now),
    )

    execute_query(
        """
        UPDATE conversations
        SET updated_at = ?
        WHERE session_id = ?
        """,
        (now, session_id),
    )


def get_recent_messages(session_id: str, limit: int = 10) -> list:
    """Retrieve recent messages in chronological order."""

    if not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("conversation_messages")
            .select("role, content, metadata, created_at")
            .eq("session_id", session_id)
            .order("id", desc=True)
            .limit(limit)
            .execute()
            .data
            or []
        )
    else:
        rows = fetch_all(
            """
            SELECT role, content, metadata, created_at
            FROM conversation_messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        )

    messages = []
    for row in reversed(rows):
        message = dict(row)
        message["metadata"] = _parse_metadata(message.get("metadata"))
        messages.append(message)

    return messages


def get_conversation_history(session_id: str) -> list:
    """Retrieve the complete conversation history."""

    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = (
            client.table("conversation_messages")
            .select("role, content, metadata, created_at")
            .eq("session_id", session_id)
            .order("id", desc=False)
            .execute()
            .data
            or []
        )
    else:
        rows = fetch_all(
            """
            SELECT role, content, metadata, created_at
            FROM conversation_messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        )

    messages = []
    for row in rows:
        message = dict(row)
        message["metadata"] = _parse_metadata(message.get("metadata"))
        messages.append(message)

    return messages


def get_conversations(limit: int = 20) -> list:
    """Retrieve recent conversations with their first user message."""

    if not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        conversations = (
            client.table("conversations")
            .select("session_id, title, created_at, updated_at")
            .order("updated_at", desc=True)
            .limit(limit)
            .execute()
            .data
            or []
        )
        if not conversations:
            return []

        session_ids = [c["session_id"] for c in conversations]
        user_messages = (
            client.table("conversation_messages")
            .select("session_id, content, id")
            .in_("session_id", session_ids)
            .eq("role", "user")
            .order("id", desc=False)
            .execute()
            .data
            or []
        )

        previews = {}
        for msg in user_messages:
            sid = msg["session_id"]
            if sid not in previews:
                previews[sid] = msg["content"]

        return [
            {
                "session_id": c["session_id"],
                "title": c["title"],
                "created_at": c["created_at"],
                "updated_at": c["updated_at"],
                "preview": previews.get(c["session_id"]),
            }
            for c in conversations
        ]

    rows = fetch_all(
        """
        SELECT
            c.session_id,
            c.title,
            c.created_at,
            c.updated_at,
            (
                SELECT m.content
                FROM conversation_messages AS m
                WHERE m.session_id = c.session_id
                  AND m.role = 'user'
                ORDER BY m.id ASC
                LIMIT 1
            ) AS preview
        FROM conversations AS c
        ORDER BY c.updated_at DESC
        LIMIT ?
        """,
        (limit,),
    )

    return [dict(row) for row in rows]


def delete_conversation(session_id: str) -> bool:
    """Delete a conversation and all of its messages."""

    if not session_id or not str(session_id).strip():
        raise ValueError("Session ID cannot be empty.")

    if is_supabase_mode():
        client = get_active_supabase_client()
        existing = (
            client.table("conversations")
            .select("session_id")
            .eq("session_id", session_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not existing:
            return False

        client.table("conversation_messages").delete().eq(
            "session_id", session_id
        ).execute()
        client.table("conversations").delete().eq(
            "session_id", session_id
        ).execute()
        return True

    existing = fetch_one(
        "SELECT session_id FROM conversations WHERE session_id = ?",
        (session_id,),
    )
    if not existing:
        return False

    execute_query(
        """
        DELETE FROM conversation_messages
        WHERE session_id = ?
        """,
        (session_id,),
    )

    execute_query(
        """
        DELETE FROM conversations
        WHERE session_id = ?
        """,
        (session_id,),
    )

    return True