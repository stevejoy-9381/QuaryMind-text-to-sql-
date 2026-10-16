"""Tests for conversation history, saved questions, and cross-user isolation.

Verifies:
1. Strict user isolation: User A cannot read or delete User B's history.
2. Strict user isolation: User A cannot view, delete, or run User B's saved questions.
3. Admin override: Admin can access conversations and saved questions across all users.
4. History pagination and text search.
5. Result summaries cap stored rows at 50 to prevent database bloat.
6. Re-running a saved question executes and streams events.
"""

from datetime import datetime, timezone
import json
from typing import Any, Generator
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.llm import LLMProvider, LLMResult
from app.api.chat import question_rate_limiter, set_llm_provider
from app.api.history import summarize_execution_rows
from app.core.security import create_access_token
from app.db.models import Base, Conversation, Message, Role, RolePermission, SavedQuestion, User
from app.db.session import get_db
from app.main import app
from app.security.access import TABLE_SCHEMAS


class MockHistoryLLM(LLMProvider):
    """Predictable mock LLM provider for history re-run tests."""

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> LLMResult:
        return LLMResult(
            text='{"sql": "SELECT branch_id, name FROM branches LIMIT 5", "reasoning": "Mock test", "assumptions": []}',
            input_tokens=10,
            output_tokens=10,
            latency_ms=5.0,
            model="mock-history-llm",
        )


@pytest.fixture(name="db_session")
def fixture_db_session():
    """Create in-memory SQLite database seeded with roles, permissions, and test users."""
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

    # Seed permissions
    perms = []
    for tbl, cols in TABLE_SCHEMAS.items():
        perms.append(RolePermission(role_id=1, table_name=tbl, allowed_columns=cols))
        perms.append(RolePermission(role_id=2, table_name=tbl, allowed_columns=[c for c in cols if c not in ("email", "phone")] if tbl == "customers" else cols))
    for tbl in ["branches", "products", "categories", "orders", "order_items"]:
        perms.append(RolePermission(role_id=3, table_name=tbl, allowed_columns=TABLE_SCHEMAS[tbl]))
    session.add_all(perms)

    # Seed users: User 1 (Alice, viewer), User 2 (Bob, viewer), User 3 (Charlie, admin)
    user_alice = User(id=1, email="alice@querymind.com", password_hash="hash", role_id=3)
    user_bob = User(id=2, email="bob@querymind.com", password_hash="hash", role_id=3)
    user_admin = User(id=3, email="admin@querymind.com", password_hash="hash", role_id=1)
    session.add_all([user_alice, user_bob, user_admin])
    session.commit()

    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(name="client")
def fixture_client(db_session):
    """Create FastAPI test client with database override and mock LLM."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    question_rate_limiter.reset()
    mock_llm = MockHistoryLLM()
    set_llm_provider(mock_llm)

    with TestClient(app) as test_client:
        yield test_client

    set_llm_provider(None)
    app.dependency_overrides.clear()


def _get_auth_headers(user_id: int) -> dict[str, str]:
    """Helper creating Bearer authorization headers for a given user ID."""
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


# ------------------------------------------------------------------------------
# 1. User Isolation Tests (Prompt 21 Acceptance Core)
# ------------------------------------------------------------------------------

def test_user_cannot_read_another_users_history(client, db_session) -> None:
    """Verify User B cannot access or view User A's private conversation."""
    headers_alice = _get_auth_headers(1)
    headers_bob = _get_auth_headers(2)

    # Alice creates a conversation with a message
    conv_alice = Conversation(id="conv-alice-001", user_id=1, title="Alice Secret Query")
    db_session.add(conv_alice)
    db_session.flush()

    msg = Message(
        conversation_id="conv-alice-001",
        role="assistant",
        content="Secret revenue report",
        sql="SELECT 1",
        status="DONE",
    )
    db_session.add(msg)
    db_session.commit()

    # 1. Bob lists history: Alice's conversation must NOT appear
    resp_bob_list = client.get("/history", headers=headers_bob)
    assert resp_bob_list.status_code == 200
    bob_items = resp_bob_list.json()["items"]
    assert all(item["id"] != "conv-alice-001" for item in bob_items)

    # 2. Bob directly requests Alice's conversation: must be forbidden (HTTP 403)
    resp_bob_get = client.get("/history/conv-alice-001", headers=headers_bob)
    assert resp_bob_get.status_code == 403
    error_data = resp_bob_get.json()
    assert error_data["code"] == "FORBIDDEN"
    assert "permission" in error_data["message"].lower()

    # 3. Alice can access her own conversation without issue
    resp_alice_get = client.get("/history/conv-alice-001", headers=headers_alice)
    assert resp_alice_get.status_code == 200
    assert resp_alice_get.json()["id"] == "conv-alice-001"


def test_user_cannot_delete_another_users_history(client, db_session) -> None:
    """Verify User B cannot delete User A's conversation."""
    headers_bob = _get_auth_headers(2)

    conv_alice = Conversation(id="conv-alice-002", user_id=1, title="Alice Vital Data")
    db_session.add(conv_alice)
    db_session.commit()

    # Bob attempts to delete Alice's conversation
    resp = client.delete("/history/conv-alice-002", headers=headers_bob)
    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"

    # Verify conversation still exists
    persisted = db_session.query(Conversation).filter(Conversation.id == "conv-alice-002").first()
    assert persisted is not None


def test_user_cannot_read_or_delete_another_users_saved_questions(client, db_session) -> None:
    """Verify User B cannot list, delete, or run User A's saved questions."""
    headers_alice = _get_auth_headers(1)
    headers_bob = _get_auth_headers(2)

    # Alice saves a question
    resp_alice = client.post(
        "/saved",
        json={"question": "What are our best selling products?", "label": "Top Products"},
        headers=headers_alice,
    )
    assert resp_alice.status_code == 201
    alice_saved_id = resp_alice.json()["id"]

    # Bob lists saved questions: Alice's question must NOT appear
    resp_bob_list = client.get("/saved", headers=headers_bob)
    assert resp_bob_list.status_code == 200
    assert all(item["id"] != alice_saved_id for item in resp_bob_list.json())

    # Bob attempts to delete Alice's saved question
    resp_bob_delete = client.delete(f"/saved/{alice_saved_id}", headers=headers_bob)
    assert resp_bob_delete.status_code == 403
    assert resp_bob_delete.json()["code"] == "FORBIDDEN"

    # Bob attempts to re-run Alice's saved question
    resp_bob_run = client.post(f"/saved/{alice_saved_id}/run", headers=headers_bob)
    assert resp_bob_run.status_code == 403
    assert resp_bob_run.json()["code"] == "FORBIDDEN"


# ------------------------------------------------------------------------------
# 2. Admin Override Tests
# ------------------------------------------------------------------------------

def test_admin_can_access_all_conversations_and_saved_questions(client, db_session) -> None:
    """Verify administrator has visibility across all user conversations and saved questions."""
    headers_admin = _get_auth_headers(3)

    # Seed conversation for Alice (user 1) and Bob (user 2)
    db_session.add_all([
        Conversation(id="conv-user-1", user_id=1, title="Alice Store Review"),
        Conversation(id="conv-user-2", user_id=2, title="Bob Order Counts"),
        SavedQuestion(id=10, user_id=1, question="Alice pinned query"),
        SavedQuestion(id=20, user_id=2, question="Bob pinned query"),
    ])
    db_session.commit()

    # Admin lists history: both conversations appear
    resp_history = client.get("/history", headers=headers_admin)
    assert resp_history.status_code == 200
    conv_ids = [c["id"] for c in resp_history.json()["items"]]
    assert "conv-user-1" in conv_ids
    assert "conv-user-2" in conv_ids

    # Admin accesses Alice's conversation directly
    resp_conv1 = client.get("/history/conv-user-1", headers=headers_admin)
    assert resp_conv1.status_code == 200
    assert resp_conv1.json()["id"] == "conv-user-1"

    # Admin lists saved questions: both appear
    resp_saved = client.get("/saved", headers=headers_admin)
    assert resp_saved.status_code == 200
    saved_ids = [s["id"] for s in resp_saved.json()]
    assert 10 in saved_ids
    assert 20 in saved_ids


# ------------------------------------------------------------------------------
# 3. Row Summarization Tests (Prompt 21 Step 3)
# ------------------------------------------------------------------------------

def test_result_summary_truncates_at_50_rows() -> None:
    """Verify result summaries store at most 50 sample rows while preserving counts."""
    # Generate 150 dummy rows
    columns = [{"name": "id"}, {"name": "val"}]
    large_row_set = [[i, f"item-{i}"] for i in range(150)]

    summary = summarize_execution_rows(
        columns=columns,
        rows=large_row_set,
        row_count=150,
        truncated=False,
        duration_ms=42.5,
    )

    # WHY: Must never store more than 50 rows in the summary payload
    assert len(summary["sample_rows"]) == 50
    assert summary["sample_count"] == 50
    assert summary["total_row_count"] == 150
    assert summary["truncated"] is True
    assert summary["duration_ms"] == 42.5


# ------------------------------------------------------------------------------
# 4. History Search and Pagination Tests
# ------------------------------------------------------------------------------

def test_history_search_and_pagination(client, db_session) -> None:
    """Verify text search matches titles and pagination slices correctly."""
    headers_alice = _get_auth_headers(1)

    # Seed 5 conversations for Alice
    for i in range(1, 6):
        title = f"Retail Branch Audit {i}" if i % 2 == 0 else f"Inventory Report {i}"
        db_session.add(Conversation(id=f"conv-search-{i}", user_id=1, title=title))
    db_session.commit()

    # Pagination: page 1 with page_size=2
    resp_page = client.get("/history?page=1&page_size=2", headers=headers_alice)
    assert resp_page.status_code == 200
    data = resp_page.json()
    assert len(data["items"]) == 2
    assert data["total"] == 5
    assert data["total_pages"] == 3

    # Search filter matching "Branch"
    resp_search = client.get("/history?search=Branch", headers=headers_alice)
    assert resp_search.status_code == 200
    search_items = resp_search.json()["items"]
    assert len(search_items) == 2
    assert all("Branch" in item["title"] for item in search_items)


# ------------------------------------------------------------------------------
# 5. Saved Question Re-Run Streaming Test
# ------------------------------------------------------------------------------

def test_re_run_saved_question_streams_and_archives(client, db_session) -> None:
    """Verify POST /saved/{id}/run re-executes pinned question and streams live events."""
    headers_alice = _get_auth_headers(1)

    # Seed saved question for Alice
    saved = SavedQuestion(id=99, user_id=1, question="List all branches", label="Branch List")
    db_session.add(saved)
    db_session.commit()

    with client.stream("POST", "/saved/99/run", headers=headers_alice) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        events = []
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: "):]))

        assert len(events) >= 2
        event_types = [ev["type"] for ev in events]
        assert "step" in event_types
        assert "done" in event_types
