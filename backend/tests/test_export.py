"""Unit and integration tests for CSV export, shareable reports, and link lifecycle.

Verifies:
1. GET /export/{message_id}.csv streams a CSV with UTF-8 BOM (Excel compatible).
2. POST /share/{message_id} creates a 32-character token with 7-day expiry.
3. GET /r/{token} returns question, SQL, table, chart spec, explanation without requiring login.
4. Public reports never return user metadata.
5. Revoking a link terminates public access (HTTP 410).
6. Expired link terminates public access (HTTP 410).
7. Non-owner cannot revoke another user's shared link (HTTP 403).
8. Customer personal fields (email, phone) are stripped for non-admin owners.
"""

import codecs
import csv
from datetime import datetime, timedelta, timezone
import io
from typing import Any
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.export import SharedReport, router as export_router
from app.core.security import create_access_token
from app.db.models import Base, Conversation, Message, Role, RolePermission, User
from app.db.session import get_db
from app.main import app
from app.security.access import TABLE_SCHEMAS

# Mount export router onto app for test execution
app.include_router(export_router)


@pytest.fixture(name="db_session")
def fixture_db_session():
    """Create in-memory SQLite database seeded with roles and test users."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()

    # Seed roles
    roles = [
        Role(id=1, name="admin"),
        Role(id=2, name="analyst"),
        Role(id=3, name="viewer"),
    ]
    session.add_all(roles)
    session.flush()

    # Seed users: User 1 (Alice, analyst), User 2 (Bob, viewer), User 3 (Charlie, admin)
    user_alice = User(id=1, email="alice@querymind.com", password_hash="hash", role_id=2)
    user_bob = User(id=2, email="bob@querymind.com", password_hash="hash", role_id=3)
    user_admin = User(id=3, email="admin@querymind.com", password_hash="hash", role_id=1)
    session.add_all([user_alice, user_bob, user_admin])
    session.commit()

    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(name="client")
def fixture_client(db_session):
    """Create FastAPI test client with database dependency override."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _get_auth_headers(user_id: int) -> dict[str, str]:
    """Helper generating bearer authorization header."""
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


# ------------------------------------------------------------------------------
# 1. CSV Export Correctness Tests (UTF-8 BOM for Excel)
# ------------------------------------------------------------------------------

def test_csv_export_streams_utf8_bom_and_correct_rows(client, db_session) -> None:
    """Verify CSV export contains UTF-8 BOM bytes and correctly parses rows."""
    # Seed conversation and message
    conv = Conversation(id="conv-csv-1", user_id=1, title="Store Performance")
    db_session.add(conv)
    db_session.flush()

    summary_data = {
        "columns": [{"name": "branch_id"}, {"name": "branch_name"}, {"name": "revenue"}],
        "sample_rows": [
            [1, "Charminar Mart - Banjara Hills", 125000.50],
            [2, "Charminar Mart - Indiranagar", 98500.00],
        ],
        "row_count": 2,
        "truncated": False,
    }
    msg = Message(
        id=101,
        conversation_id="conv-csv-1",
        role="assistant",
        content="Revenue breakdown by branch",
        sql="SELECT branch_id, branch_name, revenue FROM branches",
        result_summary=summary_data,
        status="DONE",
    )
    db_session.add(msg)
    db_session.commit()

    headers_alice = _get_auth_headers(1)
    resp = client.get("/export/101.csv", headers=headers_alice)
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert 'attachment; filename="export_101.csv"' in resp.headers["content-disposition"]

    raw_bytes = resp.content

    # WHY: First 3 bytes must be the UTF-8 Byte Order Mark (0xEF, 0xBB, 0xBF) for Excel to detect encoding
    assert raw_bytes.startswith(codecs.BOM_UTF8)

    # Decode payload without BOM and parse CSV
    csv_text = raw_bytes.decode("utf-8-sig")
    reader = list(csv.reader(io.StringIO(csv_text)))

    assert len(reader) == 3
    # Header row
    assert reader[0] == ["branch_id", "branch_name", "revenue"]
    # Data row 1
    assert reader[1] == ["1", "Charminar Mart - Banjara Hills", "125000.5"]
    # Data row 2
    assert reader[2] == ["2", "Charminar Mart - Indiranagar", "98500.0"]


# ------------------------------------------------------------------------------
# 2. Share Link Generation Tests (32 characters, 7 days expiry)
# ------------------------------------------------------------------------------

def test_share_link_creation(client, db_session) -> None:
    """Verify POST /share/{message_id} returns 32-character token with 7-day expiry."""
    conv = Conversation(id="conv-share-1", user_id=1, title="Sales Overview")
    db_session.add(conv)
    db_session.flush()

    msg = Message(
        id=202,
        conversation_id="conv-share-1",
        role="assistant",
        content="Sales insights",
        sql="SELECT 1",
        result_summary={"columns": ["col1"], "sample_rows": [[42]]},
        status="DONE",
    )
    db_session.add(msg)
    db_session.commit()

    headers_alice = _get_auth_headers(1)
    resp = client.post("/share/202", headers=headers_alice)
    assert resp.status_code == 201
    data = resp.json()

    # WHY: Must be exactly 32 random characters
    assert len(data["token"]) == 32
    assert data["url"] == f"/r/{data['token']}"

    # Verify 7-day expiry
    expires_at = datetime.fromisoformat(data["expires_at"])
    now = datetime.now(timezone.utc)
    delta = expires_at - now
    assert 6 <= delta.days <= 7


# ------------------------------------------------------------------------------
# 3. Public Read-Only Report View Tests (No Auth Required, No User Data)
# ------------------------------------------------------------------------------

def test_public_report_view_without_login(client, db_session) -> None:
    """Verify GET /r/{token} returns question, SQL, table, chart_spec without authentication."""
    conv = Conversation(id="conv-pub-1", user_id=1, title="Q3 Product Trends")
    db_session.add(conv)
    db_session.flush()

    msg = Message(
        id=303,
        conversation_id="conv-pub-1",
        role="assistant",
        content="Executive summary: sales grew by 15%",
        sql="SELECT product_id, sku FROM products LIMIT 5",
        result_summary={
            "columns": [{"name": "product_id"}, {"name": "sku"}],
            "sample_rows": [[1, "CM-01-0001"]],
        },
        chart_spec={"kind": "bar", "x": "sku", "y": "sales"},
        status="DONE",
    )
    db_session.add(msg)
    db_session.flush()

    shared = SharedReport(
        token="0123456789abcdef0123456789abcdef",
        message_id=303,
        created_by_user_id=1,
        owner_role="analyst",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        revoked=False,
    )
    db_session.add(shared)
    db_session.commit()

    # GET /r/{token} without any Authorization header
    resp = client.get("/r/0123456789abcdef0123456789abcdef")
    assert resp.status_code == 200
    report = resp.json()

    assert report["question"] == "Q3 Product Trends"
    assert report["sql"] == "SELECT product_id, sku FROM products LIMIT 5"
    assert "table" in report
    assert report["chart_spec"]["kind"] == "bar"
    assert "Executive summary" in report["explanation"]

    # WHY: Must never expose user metadata (id, email, password) in public report
    assert "user" not in report
    assert "user_id" not in report
    assert "email" not in report


# ------------------------------------------------------------------------------
# 4. Expiry and Revocation Tests
# ------------------------------------------------------------------------------

def test_revoked_link_returns_http_410(client, db_session) -> None:
    """Verify owner can revoke link and subsequent public requests receive HTTP 410."""
    headers_alice = _get_auth_headers(1)

    shared = SharedReport(
        token="abcdef0123456789abcdef0123456789",
        message_id=1,
        created_by_user_id=1,
        owner_role="analyst",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        revoked=False,
    )
    db_session.add(shared)
    db_session.commit()

    # Alice revokes link
    resp_revoke = client.post("/share/abcdef0123456789abcdef0123456789/revoke", headers=headers_alice)
    assert resp_revoke.status_code == 200
    assert resp_revoke.json()["status"] == "revoked"

    # Public request must be rejected with HTTP 410
    resp_public = client.get("/r/abcdef0123456789abcdef0123456789")
    assert resp_public.status_code == 410
    assert resp_public.json()["code"] == "LINK_REVOKED"


def test_expired_link_returns_http_410(client, db_session) -> None:
    """Verify link whose 7-day validity has passed is rejected with HTTP 410."""
    # Seed an expired token (expired 2 days ago)
    shared = SharedReport(
        token="fedcba9876543210fedcba9876543210",
        message_id=1,
        created_by_user_id=1,
        owner_role="analyst",
        expires_at=datetime.now(timezone.utc) - timedelta(days=2),
        revoked=False,
    )
    db_session.add(shared)
    db_session.commit()

    resp = client.get("/r/fedcba9876543210fedcba9876543210")
    assert resp.status_code == 410
    assert resp.json()["code"] == "LINK_EXPIRED"


def test_non_owner_cannot_revoke_shared_link(client, db_session) -> None:
    """Verify User B cannot revoke User A's share link."""
    headers_bob = _get_auth_headers(2)

    shared = SharedReport(
        token="11112222333344445555666677778888",
        message_id=1,
        created_by_user_id=1,  # Alice is owner
        owner_role="analyst",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        revoked=False,
    )
    db_session.add(shared)
    db_session.commit()

    # Bob attempts to revoke Alice's link
    resp = client.post("/share/11112222333344445555666677778888/revoke", headers=headers_bob)
    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


# ------------------------------------------------------------------------------
# 5. Customer Personal Fields Privacy in Shared Reports
# ------------------------------------------------------------------------------

def test_customer_personal_fields_stripped_for_non_admin_owner(client, db_session) -> None:
    """Verify customer email and phone are removed from shared reports created by non-admins."""
    conv = Conversation(id="conv-pii-1", user_id=1, title="Customer Contacts")
    db_session.add(conv)
    db_session.flush()

    # Result containing customer email and phone
    msg = Message(
        id=404,
        conversation_id="conv-pii-1",
        role="assistant",
        content="Customer contact list",
        sql="SELECT customer_id, full_name, email, phone FROM customers",
        result_summary={
            "columns": [{"name": "customer_id"}, {"name": "full_name"}, {"name": "email"}, {"name": "phone"}],
            "sample_rows": [
                [10, "Aarav Sharma", "aarav@gmail.com", "+919876543210"],
            ],
        },
        status="DONE",
    )
    db_session.add(msg)
    db_session.flush()

    shared = SharedReport(
        token="99998888777766665555444433332222",
        message_id=404,
        created_by_user_id=1,
        owner_role="analyst",  # Non-admin
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        revoked=False,
    )
    db_session.add(shared)
    db_session.commit()

    resp = client.get("/r/99998888777766665555444433332222")
    assert resp.status_code == 200
    table = resp.json()["table"]

    # WHY: Prompt specifically prohibits exposing customer personal fields in shared reports for non-admin owners
    col_names = [c["name"].lower() for c in table["columns"]]
    assert "email" not in col_names
    assert "phone" not in col_names
    assert "customer_id" in col_names
    assert "full_name" in col_names

    # Check rows do not contain the stripped email or phone values
    row_values = table["rows"][0]
    assert "aarav@gmail.com" not in row_values
    assert "+919876543210" not in row_values
