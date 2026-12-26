"""
app/models/token_blocklist.py
-----------------------------
Database helpers for `revoked_tokens` (used to invalidate JWTs on logout).
"""

from datetime import datetime

from app.db import db_cursor


def revoke_token(jti: str, user_id: int | None, expires_at: datetime | None) -> None:
    """Add a JWT's unique ID (jti) to the blocklist so it cannot be reused."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            INSERT IGNORE INTO revoked_tokens (jti, user_id, expires_at)
            VALUES (%s, %s, %s)
            """,
            (jti, user_id, expires_at),
        )


def is_token_revoked(jti: str) -> bool:
    """Return True if the JWT ID has already been logged out / revoked."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            "SELECT 1 FROM revoked_tokens WHERE jti = %s LIMIT 1",
            (jti,),
        )
        return cursor.fetchone() is not None
