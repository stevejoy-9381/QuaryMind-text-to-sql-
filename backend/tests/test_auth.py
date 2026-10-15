"""Tests for authentication, session management, and RBAC authorization.

Verifies:
1. User signup (first user is admin, later users are viewer).
2. Password minimum length requirement (>= 10 characters).
3. Secure password hashing with bcrypt (plain passwords never stored).
4. Duplicate email registration rejection.
5. User login and JWT access token generation (60-minute expiry).
6. Incorrect password rejection (HTTP 401).
7. Non-existent email login rejection (HTTP 401).
8. In-memory login rate limiting (HTTP 429 after 5 attempts/min per IP).
9. Protected /auth/me profile retrieval with valid JWT.
10. Protected /auth/me returns HTTP 401 without token.
11. Protected /auth/me returns HTTP 401 with expired token.
12. Password hash is NEVER returned in response payloads.
"""

from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import (
    create_access_token,
    hash_password,
    login_rate_limiter,
    verify_password,
)
from app.db.models import Base, Role, User
from app.db.session import get_db
from app.main import app


# ------------------------------------------------------------------------------
# Test Fixtures: Isolated in-memory database with seeded roles
# ------------------------------------------------------------------------------

@pytest.fixture(name="db_session")
def fixture_db_session():
    """Create an isolated in-memory SQLite database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()

    # Seed required roles: admin, analyst, viewer
    session.add_all([
        Role(id=1, name="admin"),
        Role(id=2, name="analyst"),
        Role(id=3, name="viewer"),
    ])
    session.commit()

    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(name="client")
def fixture_client(db_session):
    """Create a FastAPI test client with database dependency override."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    # Reset rate limiter before each test
    login_rate_limiter.reset()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    login_rate_limiter.reset()


# ------------------------------------------------------------------------------
# Unit Tests for Cryptography and Security Functions
# ------------------------------------------------------------------------------

def test_bcrypt_hashing_and_verification():
    """Verify that bcrypt hashes properly and matches valid passwords."""
    plain = "SuperSecret123!"
    hashed = hash_password(plain)

    # Must start with standard bcrypt prefix
    assert hashed.startswith("$2b$") or hashed.startswith("$2a$")
    assert hashed != plain
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False


def test_hash_password_rejects_short_password():
    """Passwords shorter than 10 characters must raise ValueError."""
    with pytest.raises(ValueError, match="at least 10 characters"):
        hash_password("short9chr")


# ------------------------------------------------------------------------------
# Integration Tests: Signup Workflow
# ------------------------------------------------------------------------------

def test_signup_first_user_becomes_admin(client: TestClient, db_session):
    """The very first user who signs up must receive the admin role."""
    response = client.post(
        "/auth/signup",
        json={"email": "first_user@charminarmart.com", "password": "SecurePassword10!"},
    )
    assert response.status_code == 201
    data = response.json()

    assert data["email"] == "first_user@charminarmart.com"
    assert data["role"] == "admin"
    assert "id" in data
    assert "password_hash" not in data

    # Verify directly in DB that plain password is NOT stored
    db_user = db_session.query(User).filter(User.email == "first_user@charminarmart.com").first()
    assert db_user is not None
    assert db_user.password_hash != "SecurePassword10!"
    assert verify_password("SecurePassword10!", db_user.password_hash)


def test_signup_second_user_becomes_viewer(client: TestClient):
    """Subsequent users signing up must receive the viewer role by default."""
    # First user -> admin
    res1 = client.post(
        "/auth/signup",
        json={"email": "admin@charminarmart.com", "password": "AdminPassword10!"},
    )
    assert res1.status_code == 201
    assert res1.json()["role"] == "admin"

    # Second user -> viewer
    res2 = client.post(
        "/auth/signup",
        json={"email": "analyst_person@charminarmart.com", "password": "ViewerPassword10!"},
    )
    assert res2.status_code == 201
    assert res2.json()["role"] == "viewer"


def test_signup_short_password_rejected(client: TestClient):
    """Signup attempts with passwords under 10 characters must be rejected."""
    response = client.post(
        "/auth/signup",
        json={"email": "test@charminarmart.com", "password": "short12"},
    )
    assert response.status_code == 422


def test_signup_duplicate_email_rejected(client: TestClient):
    """Attempting to sign up with an existing email must return HTTP 400."""
    payload = {"email": "duplicate@charminarmart.com", "password": "Password12345!"}
    res1 = client.post("/auth/signup", json=payload)
    assert res1.status_code == 201

    res2 = client.post("/auth/signup", json=payload)
    assert res2.status_code == 400
    assert "already registered" in res2.json()["detail"].lower()


# ------------------------------------------------------------------------------
# Integration Tests: Login Workflow
# ------------------------------------------------------------------------------

def test_login_success(client: TestClient):
    """Valid credentials must return a Bearer JWT access token valid for 60 minutes."""
    # Sign up
    client.post(
        "/auth/signup",
        json={"email": "user@charminarmart.com", "password": "ValidPassword10!"},
    )

    # Login
    response = client.post(
        "/auth/login",
        json={"email": "user@charminarmart.com", "password": "ValidPassword10!"},
    )
    assert response.status_code == 200
    data = response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 3600
    assert data["user"]["email"] == "user@charminarmart.com"
    assert "password_hash" not in data["user"]


def test_login_wrong_password_rejected(client: TestClient):
    """Login with invalid password must return HTTP 401."""
    client.post(
        "/auth/signup",
        json={"email": "user@charminarmart.com", "password": "ValidPassword10!"},
    )

    response = client.post(
        "/auth/login",
        json={"email": "user@charminarmart.com", "password": "IncorrectPassword!"},
    )
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


def test_login_nonexistent_email_rejected(client: TestClient):
    """Login with an unregistered email must return HTTP 401."""
    response = client.post(
        "/auth/login",
        json={"email": "nobody@charminarmart.com", "password": "SomePassword10!"},
    )
    assert response.status_code == 401


def test_login_rate_limiting_per_ip(client: TestClient):
    """More than 5 login attempts per minute from the same IP must trigger HTTP 429."""
    # First 5 attempts (even failed) are processed
    for i in range(5):
        res = client.post(
            "/auth/login",
            json={"email": f"trial{i}@example.com", "password": "WrongPassword1!"},
        )
        assert res.status_code == 401

    # 6th attempt must be blocked with HTTP 429
    res6 = client.post(
        "/auth/login",
        json={"email": "trial6@example.com", "password": "WrongPassword1!"},
    )
    assert res6.status_code == 429
    assert "Too many login attempts" in res6.json()["detail"]


# ------------------------------------------------------------------------------
# Integration Tests: Protected /auth/me Route
# ------------------------------------------------------------------------------

def test_get_current_user_me_success(client: TestClient):
    """Authenticated user can retrieve their profile via GET /auth/me."""
    client.post(
        "/auth/signup",
        json={"email": "profile_user@charminarmart.com", "password": "ProfilePassword10!"},
    )
    login_res = client.post(
        "/auth/login",
        json={"email": "profile_user@charminarmart.com", "password": "ProfilePassword10!"},
    )
    token = login_res.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    me = response.json()
    assert me["email"] == "profile_user@charminarmart.com"
    assert me["role"] == "admin"
    assert "password_hash" not in me


def test_get_current_user_without_token_returns_401(client: TestClient):
    """Calling /auth/me without an Authorization header must return HTTP 401."""
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert "Not authenticated" in response.json()["detail"]


def test_get_current_user_invalid_token_returns_401(client: TestClient):
    """Calling /auth/me with a corrupted token must return HTTP 401."""
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt-token"},
    )
    assert response.status_code == 401


def test_get_current_user_expired_token_returns_401(client: TestClient):
    """Calling /auth/me with an expired JWT must return HTTP 401."""
    # Create an expired token (expired 10 seconds ago)
    expired_token = create_access_token(
        data={"sub": "1", "email": "test@example.com"},
        expires_delta=timedelta(seconds=-10),
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()
