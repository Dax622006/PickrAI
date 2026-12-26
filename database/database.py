"""
database/database.py
--------------------
Member 1: Data Engineering + Database + Recommendation Data Layer
Provides SQLite database connection management, configuration, and reusable utilities.
- Relative paths (portable across clones/operating systems)
- Foreign key constraint enforcement (`PRAGMA foreign_keys = ON;`)
- Context manager support with automatic commit/rollback
- Row factory configuration for dict-like access
"""

import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple, Sequence

# Define paths relative to this file's directory so it works on any computer/OS
DATABASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(DATABASE_DIR, ".."))
DEFAULT_DB_PATH = os.path.join(DATABASE_DIR, "project.db")
DEFAULT_SCHEMA_PATH = os.path.join(DATABASE_DIR, "schema.sql")


def get_db_path(custom_path: Optional[str] = None) -> str:
    """
    Returns the resolved SQLite database path.
    Defaults to database/project.db relative to repository root.
    """
    if custom_path:
        return custom_path
    return DEFAULT_DB_PATH


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """
    Creates and returns a SQLite connection with foreign keys enabled
    and row_factory set to sqlite3.Row for clean attribute/column access.
    """
    resolved_path = get_db_path(db_path)
    os.makedirs(os.path.dirname(os.path.abspath(resolved_path)), exist_ok=True)

    conn = sqlite3.connect(resolved_path)
    # Enforce foreign key constraints
    conn.execute("PRAGMA foreign_keys = ON;")
    # Enable WAL mode for high concurrency and performance
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_db(db_path: Optional[str] = None):
    """
    Context manager providing a transactional database connection.
    Automatically commits if block succeeds, rolls back on exception,
    and cleanly closes the connection upon exit.
    """
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None, schema_path: Optional[str] = None) -> bool:
    """
    Initializes the database schema using database/schema.sql.
    Idempotent and safe to execute multiple times.
    """
    resolved_db = get_db_path(db_path)
    resolved_schema = schema_path or DEFAULT_SCHEMA_PATH

    if not os.path.exists(resolved_schema):
        raise FileNotFoundError(f"Schema file not found at: {resolved_schema}")

    with open(resolved_schema, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    with get_db(resolved_db) as conn:
        conn.executescript(schema_sql)
        _migrate_users_table(conn)

    return True


def _migrate_users_table(conn: sqlite3.Connection) -> None:
    """
    Adds login columns to a `users` table created by an older schema and
    guarantees usernames are unique (case-insensitively) at the database level.
    Safe to run repeatedly.
    """
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "username" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT COLLATE NOCASE")
    if "password_hash" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
    # NULL usernames (legacy/demo rows) are allowed and never collide with each other.
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")


def execute_query(query: str, params: Sequence[Any] = (), db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Executes a SELECT query and returns a list of dictionaries.
    Uses parameterized SQL to protect against SQL injection.
    """
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def execute_one(query: str, params: Sequence[Any] = (), db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Executes a SELECT query and returns a single row as a dictionary, or None.
    """
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        row = cursor.fetchone()
        return dict(row) if row else None


def execute_insert(query: str, params: Sequence[Any] = (), db_path: Optional[str] = None) -> int:
    """
    Executes an INSERT statement and returns the inserted rowid.
    """
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return cursor.lastrowid


def execute_batch(query: str, param_list: Sequence[Sequence[Any]], db_path: Optional[str] = None) -> int:
    """
    Executes an executemany statement inside a transaction.
    Returns the total rows affected.
    """
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.executemany(query, param_list)
        return cursor.rowcount
