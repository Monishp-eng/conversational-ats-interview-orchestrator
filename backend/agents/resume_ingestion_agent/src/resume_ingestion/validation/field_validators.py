"""
Field-level validators: email, phone, URL, date range.
All validators return warnings — they never raise exceptions.
Invalid data is preserved with a low confidence flag per spec.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional
from urllib.parse import urlparse

import structlog

logger = structlog.get_logger()


def validate_email(email: Optional[str]) -> tuple[bool, Optional[str]]:
    """Returns (is_valid, error_message_or_None)."""
    if not email:
        return True, None
    pattern = r"^[\w.+-]+@[\w-]+\.[\w.-]+$"
    if re.match(pattern, email):
        return True, None
    return False, f"Invalid email format: '{email}'"


def validate_phone(phone: Optional[str]) -> tuple[bool, Optional[str]]:
    """Validates phone using phonenumbers library. Falls back to regex."""
    if not phone:
        return True, None
    try:
        import phonenumbers
        parsed = phonenumbers.parse(phone, None)
        if phonenumbers.is_valid_number(parsed):
            return True, None
        return False, f"Invalid phone number: '{phone}'"
    except Exception:
        # Fallback: basic pattern check
        cleaned = re.sub(r"[\s\-\(\)\+]", "", phone)
        if re.match(r"^\d{7,15}$", cleaned):
            return True, None
        return False, f"Phone number format unrecognized: '{phone}'"


def validate_url(url: Optional[str]) -> tuple[bool, Optional[str]]:
    """Returns (is_valid, error_message_or_None)."""
    if not url:
        return True, None
    try:
        parsed = urlparse(url)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return True, None
        return False, f"URL missing valid scheme or host: '{url}'"
    except Exception as exc:
        return False, f"URL parse error for '{url}': {exc}"


def validate_date_string(date_str: Optional[str], field_name: str = "date") -> tuple[bool, Optional[str]]:
    """
    Validates ISO date strings (YYYY-MM-DD, YYYY-MM, YYYY, or 'present').
    Flags dates before 1950 or in the future as warnings.
    """
    if not date_str or date_str.lower() in ("present", "current", "till date", "ongoing"):
        return True, None
    try:
        parts = date_str.split("-")
        year = int(parts[0])
        if year < 1950:
            return False, f"{field_name} year {year} is before 1950 — likely a parse error."
        if year > date.today().year + 1:
            return False, f"{field_name} year {year} is in the future."
        return True, None
    except (ValueError, IndexError):
        return False, f"Cannot parse {field_name} date: '{date_str}'"
