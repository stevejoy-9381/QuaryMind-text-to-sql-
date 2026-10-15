"""Authentication API router providing signup, login, and current user retrieval.

Endpoints:
- POST /auth/signup: Register new user (first user admin, subsequent viewers).
- POST /auth/login: Authenticate credentials, return 60-min JWT access token.
- GET /auth/me: Retrieve authenticated user profile (never returns password_hash).
"""

from datetime import datetime
import re
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import ExpiredSignatureError, JWTError
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.core.security import (
    MIN_PASSWORD_LENGTH,
    create_access_token,
    decode_access_token,
    hash_password,
    login_rate_limiter,
    validate_password_strength,
    verify_password,
)
from app.db.models import Role, User
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


# ------------------------------------------------------------------------------
# Request / Response Models
# ------------------------------------------------------------------------------

class UserResponse(BaseModel):
    """Public user profile schema. NEVER includes password_hash."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: str
    created_at: datetime


class SignupRequest(BaseModel):
    """User registration payload."""
    email: EmailStr
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH)

    @field_validator("password")
    @classmethod
    def check_password_length(cls, v: str) -> str:
        ok, err = validate_password_strength(v)
        if not ok:
            raise ValueError(err)
        return v


class LoginRequest(BaseModel):
    """User login payload."""
    email: str
    password: str


class TokenResponse(BaseModel):
    """JWT access token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600  # 60 minutes in seconds
    user: UserResponse


# ------------------------------------------------------------------------------
# Authentication Dependency
# ------------------------------------------------------------------------------

def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> UserResponse:
    """FastAPI dependency to extract and validate the current authenticated user.
    
    Raises HTTP 401 if token is missing, invalid, expired, or user does not exist.
    NEVER returns password_hash.
    """
    raw_token = token
    if not raw_token and authorization:
        parts = authorization.strip().split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            raw_token = parts[1]

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(raw_token)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role_name = user.role.name if user.role else "viewer"
    return UserResponse(
        id=user.id,
        email=user.email,
        role=role_name,
        created_at=user.created_at,
    )


# ------------------------------------------------------------------------------
# Route Handlers
# ------------------------------------------------------------------------------

@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> UserResponse:
    """Register a new user account.
    
    - First signed-up user becomes admin.
    - Subsequent users become viewer by default.
    - Passwords must be at least 10 characters and are hashed with bcrypt.
    """
    clean_email = payload.email.lower().strip()

    # Check for existing email
    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # First user becomes admin, subsequent users become viewer
    user_count = db.query(User).count()
    target_role_name = "admin" if user_count == 0 else "viewer"

    role = db.query(Role).filter(Role.name == target_role_name).first()
    if not role:
        # Guarantee role exists if seed hasn't run
        role = Role(name=target_role_name)
        db.add(role)
        db.flush()

    new_user = User(
        email=clean_email,
        password_hash=hash_password(payload.password),
        role_id=role.id,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return UserResponse(
        id=new_user.id,
        email=new_user.email,
        role=target_role_name,
        created_at=new_user.created_at,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate user credentials and issue a 60-minute JWT access token.
    
    Enforces in-memory rate limiting: max 5 attempts per minute per IP address.
    Supports both JSON and form-encoded credentials.
    """
    # 1. Rate Limiting Check
    client_ip = request.client.host if request.client else "unknown"
    if login_rate_limiter.is_rate_limited(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
        )
    # Record attempt
    login_rate_limiter.record_attempt(client_ip)

    # 2. Extract Credentials (supports JSON or form-data)
    email = ""
    password = ""
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            body = await request.json()
            email = str(body.get("email", "")).strip().lower()
            password = str(body.get("password", ""))
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON payload",
            )
    else:
        try:
            form = await request.form()
            email = str(form.get("username") or form.get("email") or "").strip().lower()
            password = str(form.get("password", ""))
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid form data",
            )

    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # 3. Verify user and password
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # 4. Generate JWT access token (valid 60 minutes = 3600 seconds)
    role_name = user.role.name if user.role else "viewer"
    token = create_access_token(
        data={"sub": str(user.id), "email": user.email, "role": role_name}
    )

    user_profile = UserResponse(
        id=user.id,
        email=user.email,
        role=role_name,
        created_at=user.created_at,
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=3600,
        user=user_profile,
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    return current_user
