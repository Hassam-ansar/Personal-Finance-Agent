import getpass
import sqlite3
from pathlib import Path

from config.supabase_client import get_supabase_client

SQLITE_DB_PATH = Path("database") / "finance.db"
BATCH_SIZE = 50


def to_iso_utc(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if "T" not in text and " " in text:
        text = text.replace(" ", "T", 1)
    if text.endswith("Z") or "+" in text[10:]:
        return text
    return f"{text}+00:00"


def to_date(value):
    if value is None:
        return None
    text = str(value).strip()
    return text[:10] if text else None


def fetch_sqlite_rows(conn, query):
    cursor = conn.execute(query)
    return [dict(row) for row in cursor.fetchall()]


def get_remote_count(client, table_name):
    response = (
        client.table(table_name)
        .select("id", count="exact")
        .limit(1)
        .execute()
    )
    return response.count or 0


def batch_insert(client, table_name, rows):
    for start in range(0, len(rows), BATCH_SIZE):
        chunk = rows[start : start + BATCH_SIZE]
        client.table(table_name).insert(chunk).execute()


def batch_upsert(client, table_name, rows, on_conflict):
    for start in range(0, len(rows), BATCH_SIZE):
        chunk = rows[start : start + BATCH_SIZE]
        client.table(table_name).upsert(
            chunk,
            on_conflict=on_conflict,
        ).execute()


def main():
    if not SQLITE_DB_PATH.exists():
        raise FileNotFoundError(f"SQLite database not found: {SQLITE_DB_PATH}")

    print("=== FinanceAI: SQLite -> Supabase Migration ===")
    print("This reads database\\finance.db in READ-ONLY mode.")
    print("Use your registered email/password FinanceAI account.\n")

    email = input("FinanceAI account email: ").strip()
    password = getpass.getpass("FinanceAI account password (hidden): ")

    if not email or not password:
        print("Migration cancelled: email and password are required.")
        return

    client = get_supabase_client()
    sqlite_conn = None

    try:
        auth_response = client.auth.sign_in_with_password(
            {"email": email, "password": password}
        )
        user = auth_response.user
        if user is None:
            raise RuntimeError("Authentication failed: no user returned.")

        user_id = user.id
        print(f"\nAuthenticated as {user.email}")

        sqlite_conn = sqlite3.connect(
            f"file:{SQLITE_DB_PATH.resolve().as_posix()}?mode=ro",
            uri=True,
        )
        sqlite_conn.row_factory = sqlite3.Row

        # 1. Categories
        sqlite_categories = fetch_sqlite_rows(
            sqlite_conn,
            "SELECT id, name, category_type, created_at FROM categories ORDER BY id",
        )
        category_payload = [
            {
                "user_id": user_id,
                "name": row["name"],
                "category_type": row["category_type"],
                "created_at": to_iso_utc(row["created_at"]),
            }
            for row in sqlite_categories
        ]
        if category_payload:
            batch_upsert(client, "categories", category_payload, "user_id,name")

        remote_categories = (
            client.table("categories").select("id, name").execute().data or []
        )
        name_to_remote_id = {c["name"]: c["id"] for c in remote_categories}
        old_cat_to_new_cat = {
            row["id"]: name_to_remote_id[row["name"]]
            for row in sqlite_categories
            if row["name"] in name_to_remote_id
        }
        print(f"categories: migrated/synced {len(category_payload)} rows")

        # 2. Transactions (skip if already populated to prevent duplicates)
        sqlite_tx = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT transaction_type, category_id, amount, description,
                   transaction_date, payment_method, created_at, updated_at
            FROM transactions ORDER BY id
            """,
        )
        existing_tx_count = get_remote_count(client, "transactions")
        if existing_tx_count > 0:
            print(
                f"transactions: skipped ({existing_tx_count} rows already exist in Supabase)"
            )
        elif sqlite_tx:
            tx_payload = [
                {
                    "user_id": user_id,
                    "transaction_type": row["transaction_type"],
                    "category_id": old_cat_to_new_cat[row["category_id"]],
                    "amount": round(float(row["amount"]), 2),
                    "description": row["description"],
                    "transaction_date": to_date(row["transaction_date"]),
                    "payment_method": row["payment_method"],
                    "created_at": to_iso_utc(row["created_at"]),
                    "updated_at": to_iso_utc(row["updated_at"]),
                }
                for row in sqlite_tx
            ]
            batch_insert(client, "transactions", tx_payload)
            print(f"transactions: inserted {len(tx_payload)} rows")

        # 3. Budgets
        sqlite_budgets = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT category_id, month, budget_amount, created_at, updated_at
            FROM budgets ORDER BY id
            """,
        )
        if sqlite_budgets:
            budget_payload = [
                {
                    "user_id": user_id,
                    "category_id": old_cat_to_new_cat[row["category_id"]],
                    "month": row["month"],
                    "budget_amount": round(float(row["budget_amount"]), 2),
                    "created_at": to_iso_utc(row["created_at"]),
                    "updated_at": to_iso_utc(row["updated_at"]),
                }
                for row in sqlite_budgets
            ]
            batch_upsert(
                client,
                "budgets",
                budget_payload,
                "user_id,category_id,month",
            )
            print(f"budgets: migrated/synced {len(budget_payload)} rows")

        # 4. Savings Goals (skip if already populated to prevent duplicates)
        sqlite_goals = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT goal_name, target_amount, current_amount, target_date,
                   status, created_at, updated_at
            FROM savings_goals ORDER BY id
            """,
        )
        existing_goals_count = get_remote_count(client, "savings_goals")
        if existing_goals_count > 0:
            print(
                f"savings_goals: skipped ({existing_goals_count} rows already exist in Supabase)"
            )
        elif sqlite_goals:
            goals_payload = [
                {
                    "user_id": user_id,
                    "goal_name": row["goal_name"],
                    "target_amount": round(float(row["target_amount"]), 2),
                    "current_amount": round(float(row["current_amount"]), 2),
                    "target_date": to_date(row["target_date"]),
                    "status": row["status"],
                    "created_at": to_iso_utc(row["created_at"]),
                    "updated_at": to_iso_utc(row["updated_at"]),
                }
                for row in sqlite_goals
            ]
            batch_insert(client, "savings_goals", goals_payload)
            print(f"savings_goals: inserted {len(goals_payload)} rows")

        # 5. Conversations
        sqlite_convs = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT session_id, title, created_at, updated_at
            FROM conversations ORDER BY id
            """,
        )
        if sqlite_convs:
            conv_payload = [
                {
                    "user_id": user_id,
                    "session_id": row["session_id"],
                    "title": row["title"],
                    "created_at": to_iso_utc(row["created_at"]),
                    "updated_at": to_iso_utc(row["updated_at"]),
                }
                for row in sqlite_convs
            ]
            batch_upsert(client, "conversations", conv_payload, "user_id,session_id")
            print(f"conversations: migrated/synced {len(conv_payload)} rows")

        valid_sessions = {row["session_id"] for row in sqlite_convs}

        # 6. Conversation Messages (skip if already populated to prevent duplicates)
        sqlite_msgs = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT session_id, role, content, metadata, created_at
            FROM conversation_messages ORDER BY id
            """,
        )
        existing_msgs_count = get_remote_count(client, "conversation_messages")
        if existing_msgs_count > 0:
            print(
                f"conversation_messages: skipped ({existing_msgs_count} rows already exist in Supabase)"
            )
        elif sqlite_msgs:
            msg_payload = []
            skipped_orphans = 0
            for row in sqlite_msgs:
                if row["session_id"] not in valid_sessions:
                    skipped_orphans += 1
                    continue
                msg_payload.append(
                    {
                        "user_id": user_id,
                        "session_id": row["session_id"],
                        "role": row["role"],
                        "content": row["content"],
                        "metadata": row["metadata"],
                        "created_at": to_iso_utc(row["created_at"]),
                    }
                )
            batch_insert(client, "conversation_messages", msg_payload)
            extra = f" (skipped {skipped_orphans} orphan)" if skipped_orphans else ""
            print(f"conversation_messages: inserted {len(msg_payload)} rows{extra}")

        # 7. Long Term Memory
        sqlite_ltm = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT memory_key, memory_value, category, metadata, created_at, updated_at
            FROM long_term_memory ORDER BY id
            """,
        )
        if sqlite_ltm:
            ltm_payload = [
                {
                    "user_id": user_id,
                    "memory_key": row["memory_key"],
                    "memory_value": row["memory_value"],
                    "category": row["category"],
                    "metadata": row["metadata"],
                    "created_at": to_iso_utc(row["created_at"]),
                    "updated_at": to_iso_utc(row["updated_at"]),
                }
                for row in sqlite_ltm
            ]
            batch_upsert(client, "long_term_memory", ltm_payload, "user_id,memory_key")
            print(f"long_term_memory: migrated/synced {len(ltm_payload)} rows")

        # 8. Memory Suggestions (skip if already populated to prevent duplicates)
        sqlite_sug = fetch_sqlite_rows(
            sqlite_conn,
            """
            SELECT memory_key, memory_value, category, source_session_id,
                   source_message, status, created_at
            FROM memory_suggestions ORDER BY id
            """,
        )
        existing_sug_count = get_remote_count(client, "memory_suggestions")
        if existing_sug_count > 0:
            print(
                f"memory_suggestions: skipped ({existing_sug_count} rows already exist in Supabase)"
            )
        elif sqlite_sug:
            sug_payload = [
                {
                    "user_id": user_id,
                    "memory_key": row["memory_key"],
                    "memory_value": row["memory_value"],
                    "category": row["category"],
                    "source_session_id": row["source_session_id"],
                    "source_message": row["source_message"],
                    "status": row["status"],
                    "created_at": to_iso_utc(row["created_at"]),
                }
                for row in sqlite_sug
            ]
            batch_insert(client, "memory_suggestions", sug_payload)
            print(f"memory_suggestions: inserted {len(sug_payload)} rows")

        # Verification summary
        print("\n=== Verification (SQLite vs Supabase) ===")
        tables = [
            "categories",
            "transactions",
            "budgets",
            "savings_goals",
            "conversations",
            "conversation_messages",
            "long_term_memory",
            "memory_suggestions",
        ]
        all_match = True
        for table in tables:
            local_count = sqlite_conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            remote_count = get_remote_count(client, table)
            status = "MATCH" if local_count == remote_count else "MISMATCH"
            if status != "MATCH":
                all_match = False
            print(
                f"{table:<24} SQLite={local_count:<4} Supabase={remote_count:<4} [{status}]"
            )

        print(
            "\nDone! All tables match."
            if all_match
            else "\nFinished with mismatches. Please share the output above."
        )

    finally:
        if sqlite_conn is not None:
            sqlite_conn.close()
        try:
            client.auth.sign_out()
        except Exception:
            pass


if __name__ == "__main__":
    main()