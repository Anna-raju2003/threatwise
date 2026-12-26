"""
app/models/user.py
------------------
Database helper functions for the `users` and `age_groups` tables.
Notice: public user queries NEVER select or return `password_hash`.
"""

from app.db import db_cursor

# Columns safe to return in API responses
PUBLIC_USER_COLUMNS = """
    u.id,
    u.username,
    u.email,
    u.date_of_birth,
    u.age,
    u.total_points,
    u.is_active,
    u.created_at,
    u.updated_at,
    ag.id AS age_group_id,
    ag.code AS age_group,
    ag.label AS age_group_label,
    ag.min_age AS age_group_min,
    ag.max_age AS age_group_max
"""


def get_age_groups() -> list[dict]:
    """Return all configured age groups from the database."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT id, code, label, min_age, max_age, description
            FROM age_groups
            ORDER BY min_age ASC
            """
        )
        return cursor.fetchall()


def get_age_group_by_code(code: str, cursor=None) -> dict | None:
    """Look up a single age group row by its code (e.g., 'teens')."""
    sql = """
        SELECT id, code, label, min_age, max_age, description
        FROM age_groups
        WHERE code = %s
    """
    if cursor is not None:
        cursor.execute(sql, (code,))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (code,))
        return cur.fetchone()


def get_age_group_for_age(age: int, cursor=None) -> dict | None:
    """Find the matching age group row in MySQL for a given numeric age."""
    sql = """
        SELECT id, code, label, min_age, max_age, description
        FROM age_groups
        WHERE %s BETWEEN min_age AND max_age
        ORDER BY min_age ASC
        LIMIT 1
    """
    if cursor is not None:
        cursor.execute(sql, (age,))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (age,))
        return cur.fetchone()


def find_by_email(email: str, include_password: bool = False) -> dict | None:
    """Find a user by email. Only login/password-change sets include_password=True."""
    extra = ", u.password_hash" if include_password else ""
    with db_cursor() as (_, cursor):
        cursor.execute(
            f"""
            SELECT {PUBLIC_USER_COLUMNS}{extra}
            FROM users u
            LEFT JOIN age_groups ag ON u.age_group_id = ag.id
            WHERE LOWER(u.email) = LOWER(%s)
            LIMIT 1
            """,
            (email,),
        )
        return cursor.fetchone()


def find_by_username(username: str) -> dict | None:
    """Find a user by username (never returns password_hash)."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            f"""
            SELECT {PUBLIC_USER_COLUMNS}
            FROM users u
            LEFT JOIN age_groups ag ON u.age_group_id = ag.id
            WHERE LOWER(u.username) = LOWER(%s)
            LIMIT 1
            """,
            (username,),
        )
        return cursor.fetchone()


def find_by_id(user_id: int, include_password: bool = False, cursor=None) -> dict | None:
    """Find a user by primary key ID."""
    extra = ", u.password_hash" if include_password else ""
    sql = f"""
        SELECT {PUBLIC_USER_COLUMNS}{extra}
        FROM users u
        LEFT JOIN age_groups ag ON u.age_group_id = ag.id
        WHERE u.id = %s
        LIMIT 1
    """
    if cursor is not None:
        cursor.execute(sql, (user_id,))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (user_id,))
        return cur.fetchone()


def create_user(
    username: str,
    email: str,
    password_hash: str,
    age: int,
    date_of_birth,
    age_group_id: int | None,
    cursor=None,
) -> int:
    """Insert a new user row and return the new user ID."""
    sql = """
        INSERT INTO users (username, email, password_hash, age, date_of_birth, age_group_id)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    params = (username, email.lower(), password_hash, age, date_of_birth, age_group_id)
    if cursor is not None:
        cursor.execute(sql, params)
        return cursor.lastrowid
    with db_cursor() as (_, cur):
        cur.execute(sql, params)
        return cur.lastrowid


def update_profile(
    user_id: int,
    username: str,
    email: str,
    age: int,
    date_of_birth,
    age_group_id: int | None,
) -> None:
    """Update permitted profile columns for a user."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            UPDATE users
            SET username = %s,
                email = %s,
                age = %s,
                date_of_birth = %s,
                age_group_id = %s
            WHERE id = %s
            """,
            (username, email.lower(), age, date_of_birth, age_group_id, user_id),
        )


def update_password(user_id: int, new_password_hash: str) -> None:
    """Save a new bcrypt password hash for the user."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (new_password_hash, user_id),
        )


def add_total_points(user_id: int, points: int, cursor) -> None:
    """Increment the cached total_points on users inside a transaction."""
    cursor.execute(
        "UPDATE users SET total_points = total_points + %s WHERE id = %s",
        (points, user_id),
    )
