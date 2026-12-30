
import hashlib
import secrets
import sqlite3
import time
from pathlib import Path

OAUTH_DB_PATH = (
    Path(__file__).resolve().parent.parent
    / "database"
    / "oauth_state.db"
)
OAUTH_EXPIRY_SECONDS = 600


def get_connection():
    OAUTH_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(OAUTH_DB_PATH, timeout=10)
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


def initialize_oauth_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS oauth_states (
                state_hash TEXT PRIMARY KEY,
                code_verifier TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)
        connection.commit()


def store_oauth_state(state: str, code_verifier: str):
    if not state or not code_verifier:
        raise ValueError("State and code verifier are required.")

    initialize_oauth_database()

    state_hash = hashlib.sha256(
        state.encode("utf-8")
    ).hexdigest()

    with get_connection() as connection:
        connection.execute(
            """
            DELETE FROM oauth_states
            WHERE created_at < ?
            """,
            (int(time.time()) - OAUTH_EXPIRY_SECONDS,),
        )

        connection.execute(
            """
            INSERT INTO oauth_states
            (state_hash, code_verifier, created_at)
            VALUES (?, ?, ?)
            """,
            (state_hash, code_verifier, int(time.time())),
        )
        connection.commit()


def create_oauth_state(code_verifier: str) -> str:
    state = secrets.token_urlsafe(32)
    store_oauth_state(state, code_verifier)
    return state


def consume_oauth_state(state: str):
    if not state:
        return None

    initialize_oauth_database()

    state_hash = hashlib.sha256(
        state.encode("utf-8")
    ).hexdigest()

    current_time = int(time.time())

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT code_verifier, created_at
            FROM oauth_states
            WHERE state_hash = ?
            """,
            (state_hash,),
        ).fetchone()

        connection.execute(
            "DELETE FROM oauth_states WHERE state_hash = ?",
            (state_hash,),
        )
        connection.commit()

    if row is None:
        return None

    code_verifier, created_at = row

    if current_time - created_at > OAUTH_EXPIRY_SECONDS:
        return None

    return code_verifier


def cleanup_expired_oauth_states():
    initialize_oauth_database()

    expiry_time = int(time.time()) - OAUTH_EXPIRY_SECONDS

    with get_connection() as connection:
        connection.execute(
            "DELETE FROM oauth_states WHERE created_at < ?",
            (expiry_time,),
        )
        connection.commit()
