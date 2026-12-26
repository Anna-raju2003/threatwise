"""
app/utils/validators.py
-----------------------
Beginner-friendly input validation helpers used across authentication,
profile updates, game submissions, and the Threat Detector.
"""

from datetime import date, datetime
import re
from urllib.parse import urlparse


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


def validate_username(username: str) -> tuple[bool, str | None]:
    """Validate username: 3-30 chars, letters/numbers/underscore/dot/hyphen."""
    if not username or not isinstance(username, str):
        return False, "Username is required."
    cleaned = username.strip()
    if not USERNAME_REGEX.match(cleaned):
        return (
            False,
            "Username must be 3 to 30 characters and contain only letters, "
            "numbers, underscores, dots, or hyphens.",
        )
    return True, None


def validate_email(email: str) -> tuple[bool, str | None]:
    """Validate email format and length."""
    if not email or not isinstance(email, str):
        return False, "Email is required."
    cleaned = email.strip().lower()
    if len(cleaned) > 254 or not EMAIL_REGEX.match(cleaned):
        return False, "Please provide a valid email address."
    return True, None


def validate_password(password: str) -> tuple[bool, str | None]:
    """
    Validate password strength.
    Requires at least 8 characters, one uppercase, one lowercase, one digit,
    and one special character.
    """
    if not password or not isinstance(password, str):
        return False, "Password is required."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must not exceed 128 characters."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one number."
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+=\[\]\\/;~`']", password):
        return False, "Password must include at least one special character."
    return True, None


def calculate_age_from_dob(dob: date, today: date | None = None) -> int:
    """Calculate a user's exact current age in full years from date_of_birth."""
    today = today or date.today()
    years = today.year - dob.year
    if (today.month, today.day) < (dob.month, dob.day):
        years -= 1
    return years


def parse_and_validate_age_or_dob(
    age_value=None,
    dob_value=None,
    age_groups: list[dict] | None = None,
) -> tuple[bool, dict | None, str | None]:
    """
    Accept either `date_of_birth` (YYYY-MM-DD) or `age` (integer).
    Returns (is_valid, {'age': int, 'date_of_birth': date|None, 'age_group': str}, error_msg).
    """
    if dob_value is None and age_value is None:
        return False, None, "Please provide either 'age' or 'date_of_birth'."

    parsed_dob = None
    calculated_age = None

    if dob_value not in (None, ""):
        if not isinstance(dob_value, str):
            return False, None, "date_of_birth must be a string in YYYY-MM-DD format."
        try:
            parsed_dob = datetime.strptime(dob_value.strip(), "%Y-%m-%d").date()
        except ValueError:
            return False, None, "date_of_birth must use YYYY-MM-DD format."
        if parsed_dob > date.today():
            return False, None, "date_of_birth cannot be in the future."
        calculated_age = calculate_age_from_dob(parsed_dob)
    else:
        if isinstance(age_value, bool):
            return False, None, "Age must be a whole number."
        try:
            calculated_age = int(age_value)
        except (TypeError, ValueError):
            return False, None, "Age must be a whole number."

    if calculated_age < 1 or calculated_age > 120:
        return False, None, "Age must be between 1 and 120."

    group_code = resolve_age_group(calculated_age, age_groups)
    if not group_code:
        min_allowed = min(g["min_age"] for g in age_groups) if age_groups else 6
        return (
            False,
            None,
            f"ThreatWise games currently support ages {min_allowed} and above.",
        )

    return (
        True,
        {
            "age": calculated_age,
            "date_of_birth": parsed_dob,
            "age_group": group_code,
        },
        None,
    )


def resolve_age_group(age: int, age_groups: list[dict] | None = None) -> str | None:
    """Return the configurable age group code (e.g., 'teens') for a given age."""
    groups = age_groups or [
        {"code": "children", "min_age": 6, "max_age": 12, "label": "Children"},
        {"code": "teens", "min_age": 13, "max_age": 17, "label": "Teens"},
        {"code": "adults", "min_age": 18, "max_age": 59, "label": "Adults"},
        {"code": "seniors", "min_age": 60, "max_age": 120, "label": "Seniors"},
    ]
    for group in groups:
        if group["min_age"] <= age <= group["max_age"]:
            return group["code"]
    # If older than the highest configured max_age, assign to the senior-most group
    highest = max(groups, key=lambda g: g["max_age"])
    if age > highest["max_age"]:
        return highest["code"]
    return None


def validate_url_format(url: str) -> tuple[bool, str | None, str | None]:
    """
    Validate URL syntax WITHOUT opening or connecting to the URL.
    Returns (is_valid, normalized_url, error_message).
    """
    if not url or not isinstance(url, str):
        return False, None, "A URL string is required."

    cleaned = url.strip()
    if len(cleaned) > 2048:
        return False, None, "URL is too long (maximum 2048 characters)."
    if any(ch.isspace() for ch in cleaned):
        return False, None, "URL must not contain spaces."

    # Allow users to paste domains like "example.com/login" by checking with scheme
    candidate = cleaned
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", cleaned):
        candidate = "http://" + cleaned

    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in ("http", "https"):
        return False, None, "Only http and https URLs are supported for inspection."
    if not parsed.hostname:
        return False, None, "URL must contain a valid hostname or domain."
    # Basic hostname check (must have a dot, localhost, or IPv4/IPv6-like format)
    host = parsed.hostname.lower()
    if host != "localhost" and "." not in host and ":" not in host:
        return False, None, "URL domain appears invalid."

    return True, cleaned, None


def is_allowed_image_extension(filename: str, allowed_extensions: set[str]) -> bool:
    """Check whether an uploaded filename ends with an allowed image extension."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions


def parse_positive_int(value, default: int | None = None) -> int | None:
    """Safely convert a query param or ID to a positive integer."""
    if value is None:
        return default
    try:
        num = int(value)
        return num if num > 0 else None
    except (TypeError, ValueError):
        return None
