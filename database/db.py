
import sqlite3

from pathlib import Path
from contextlib import contextmanager

from config.settings import DATABASE_PATH


# ============================================
# DATABASE CONFIGURATION
# ============================================

DB_PATH = Path(DATABASE_PATH)


# ============================================
# DATABASE CONNECTION
# ============================================

def get_connection():
    """
    Create and return a SQLite database connection.
    """

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        str(DB_PATH),
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ============================================
# DATABASE CONTEXT MANAGER
# ============================================

@contextmanager
def get_db_connection():
    """
    Manage database connection and transactions.

    Automatically commits successful operations
    and rolls back failed operations.
    """

    connection = get_connection()

    try:
        yield connection

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ============================================
# INITIALIZE DATABASE
# ============================================

def initialize_database():
    """
    Create all database tables and default categories.
    """

    schema_path = Path(__file__).with_name(
        "schema.sql"
    )

    if not schema_path.exists():
        raise FileNotFoundError(
            f"Database schema not found: {schema_path}"
        )

    schema = schema_path.read_text(
        encoding="utf-8"
    )

    connection = get_connection()

    try:
        connection.executescript(schema)

    finally:
        connection.close()

    print("FinanceAI database initialized successfully!")


# ============================================
# EXECUTE DATABASE QUERY
# ============================================

def execute_query(query, parameters=()):
    """
    Execute INSERT, UPDATE or DELETE queries.

    Returns the ID of the affected or inserted row.
    """

    with get_db_connection() as connection:

        cursor = connection.execute(
            query,
            parameters
        )

        return cursor.lastrowid


# ============================================
# FETCH MULTIPLE RECORDS
# ============================================

def fetch_all(query, parameters=()):
    """
    Retrieve multiple database records.
    """

    with get_db_connection() as connection:

        cursor = connection.execute(
            query,
            parameters
        )

        return [dict(row) for row in cursor.fetchall()]


# ============================================
# FETCH SINGLE RECORD
# ============================================

def fetch_one(query, parameters=()):
    """
    Retrieve a single database record.
    """

    with get_db_connection() as connection:

        cursor = connection.execute(
            query,
            parameters
        )

        row = cursor.fetchone()

        return dict(row) if row else None


# ============================================
# DATABASE HEALTH CHECK
# ============================================

def check_database_connection():
    """
    Check whether SQLite is accessible.
    """

    try:

        result = fetch_one(
            "SELECT sqlite_version() AS version"
        )

        return {
            "connected": True,
            "sqlite_version": result["version"],
            "database_path": str(DB_PATH)
        }

    except sqlite3.Error as error:

        return {
            "connected": False,
            "error": str(error)
        }
