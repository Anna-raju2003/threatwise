"""
app/db.py
---------
MySQL connection pool and transaction helpers using mysql-connector-python.

Why this file exists:
- Keeps database connection logic in one clean place.
- Uses a connection pool so Flask reuses connections efficiently.
- Provides a simple `transaction()` context manager so multi-step updates
  (for example: saving an attempt + awarding points + unlocking next level)
  either ALL succeed together or ALL roll back cleanly on error.
"""

from contextlib import contextmanager
import logging

import mysql.connector
from mysql.connector import pooling
from flask import current_app

logger = logging.getLogger(__name__)

# Module-level connection pool (created lazily on first DB request)
_connection_pool = None


def init_db_pool(app) -> None:
    """Create the MySQL connection pool using values from Flask config."""
    global _connection_pool
    pool_config = {
        "pool_name": "threatwise_pool",
        "pool_size": app.config.get("DB_POOL_SIZE", 5),
        "pool_reset_session": True,
        "host": app.config["DB_HOST"],
        "port": app.config["DB_PORT"],
        "user": app.config["DB_USER"],
        "password": app.config["DB_PASSWORD"],
        "database": app.config["DB_NAME"],
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
        "autocommit": False,
    }
    _connection_pool = pooling.MySQLConnectionPool(**pool_config)
    logger.info(
        "MySQL connection pool initialized for database '%s' at %s:%s",
        app.config["DB_NAME"],
        app.config["DB_HOST"],
        app.config["DB_PORT"],
    )


def reset_db_pool() -> None:
    """Clear the cached pool (useful when reloading config or in tests)."""
    global _connection_pool
    _connection_pool = None


def get_db_connection():
    """
    Borrow one MySQL connection from the pool.
    Always close the connection when finished so it returns to the pool.
    """
    global _connection_pool
    if _connection_pool is None:
        init_db_pool(current_app)
    return _connection_pool.get_connection()


@contextmanager
def db_cursor(dictionary: bool = True):
    """
    Context manager for simple read queries or single statements.
    Automatically commits on success, rolls back on error, and closes resources.

    Usage:
        with db_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
            user = cursor.fetchone()
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield conn, cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@contextmanager
def transaction(dictionary: bool = True):
    """
    Context manager for multi-step atomic database transactions.
    All queries inside the `with` block succeed together (COMMIT) or
    revert together if any exception happens (ROLLBACK).
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        conn.start_transaction()
        yield conn, cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def check_db_health() -> bool:
    """Return True if MySQL responds to a simple ping query."""
    try:
        with db_cursor() as (_, cursor):
            cursor.execute("SELECT 1 AS ok")
            row = cursor.fetchone()
            return bool(row and row["ok"] == 1)
    except mysql.connector.Error:
        logger.exception("Database health check failed")
        return False
