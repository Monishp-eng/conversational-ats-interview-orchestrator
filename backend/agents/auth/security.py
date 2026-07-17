import bcrypt


def hash_password(password: str) -> str:
    """Hash a password using bcrypt directly (bypasses passlib version issues)."""
    password_bytes = password.encode("utf-8")[:72]  # bcrypt 72-byte limit
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its bcrypt hash."""
    password_bytes = plain_password.encode("utf-8")[:72]
    hashed_bytes = hashed_password.encode("utf-8")
    return bcrypt.checkpw(password_bytes, hashed_bytes)