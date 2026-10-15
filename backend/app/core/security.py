"""Authentication and cryptographic security utilities.

Handles:
- Bcrypt password hashing and verification.
- JWT access token generation and validation.
- In-memory rate limiting for login attempts per client IP.
- Minimum password length enforcement.
"""

from datetime import datetime, timedelta, timezone
import os
import threading
import time
from typing import Any, Optional
import bcrypt
from jose import JWTError, jwt

# Password constraints
MIN_PASSWORD_LENGTH = 10

# JWT configuration
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# Module-level runtime fallback secret if JWT_SECRET is not in environment
_RUNTIME_JWT_SECRET: Optional[str] = None


def get_jwt_secret() -> str:
    """Retrieve JWT secret from environment variable. Never hardcoded."""
    secret = os.getenv("JWT_SECRET", "").strip()
    if not secret:
        global _RUNTIME_JWT_SECRET
        if not _RUNTIME_JWT_SECRET:
            import secrets
            _RUNTIME_JWT_SECRET = secrets.token_urlsafe(32)
        return _RUNTIME_JWT_SECRET
    return secret


def hash_password(password: str) -> str:
    """Hash plain text password using bcrypt with 12 rounds."""
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plain text password against stored bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


def validate_password_strength(password: str) -> tuple[bool, Optional[str]]:
    """Validate password against minimum length requirement."""
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
    return True, None


def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Generate a signed JWT access token valid for 60 minutes by default.
    
    DO NOT log or leak the generated token.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    secret = get_jwt_secret()
    return jwt.encode(to_encode, secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token.
    
    Raises:
        JWTError: If token has expired or signature is invalid.
    """
    secret = get_jwt_secret()
    return jwt.decode(token, secret, algorithms=[ALGORITHM])


class LoginRateLimiter:
    """In-memory sliding window rate limiter for login requests per IP address."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.attempts: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def is_rate_limited(self, ip: str) -> bool:
        """Return True if the IP has exceeded max_attempts within the time window."""
        now = time.time()
        with self._lock:
            current_attempts = [
                t for t in self.attempts.get(ip, [])
                if now - t < self.window_seconds
            ]
            self.attempts[ip] = current_attempts
            return len(current_attempts) >= self.max_attempts

    def record_attempt(self, ip: str) -> None:
        """Record a login attempt from the given IP address."""
        now = time.time()
        with self._lock:
            current_attempts = [
                t for t in self.attempts.get(ip, [])
                if now - t < self.window_seconds
            ]
            current_attempts.append(now)
            self.attempts[ip] = current_attempts

    def reset(self, ip: Optional[str] = None) -> None:
        """Reset rate limiter state (useful for tests)."""
        with self._lock:
            if ip:
                self.attempts.pop(ip, None)
            else:
                self.attempts.clear()


# Global login rate limiter: 5 attempts per minute per IP
login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60)
