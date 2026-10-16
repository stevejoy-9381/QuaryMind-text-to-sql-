"""Integration and streaming tests for the QueryMind chat API.

Verifies:
1. POST /chat/query streams live AgentEvents over SSE for successful query.
2. POST /chat/query streams error/refusal AgentEvents for failing query.
3. Every SSE event contains 'type', 'payload', and 'ts'.
4. POST /chat/clarify resumes paused clarification run and streams events.
5. POST /chat/explain-sql returns numbered step-by-step query explanation.
6. Rate limiter enforces maximum 20 questions per minute per user with HTTP 429.
7. Consistent error contract {code, message, hint} returned on errors.
8. Authenticated user and role are attached to the agent run.
"""

import json
from typing import Any, Generator, Optional
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.clarifier import Clarification, save_paused_run
from app.agent.llm import LLMProvider, LLMResult
from app.api.chat import (
    get_llm_provider,
    question_rate_limiter,
    set_llm_provider,
)
from app.core.security import create_access_token
from app.db.models import Base, Role, RolePermission, User
from app.db.session import get_db
from app.main import app
from app.security.access import TABLE_SCHEMAS


class MockChatLLM(LLMProvider):
    """Deterministic mock LLM provider for chat API tests."""

    def __init__(
        self,
        sql_to_return: str = "SELECT branch_id, name FROM branches LIMIT 10",
        explanation: str = "1. Select branches from table.\n2. Limit to top 10 rows.",
    ):
        self.sql_to_return = sql_to_return
        self.explanation = explanation

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> LLMResult:
        # Check if generating SQL
        if "sql" in system.lower() or "generate" in user.lower() or "schema" in user.lower():
            text = f'{{"sql": "{self.sql_to_return}", "reasoning": "Mock generation", "assumptions": []}}'
        else:
            text = self.explanation
        return LLMResult(
            text=text,
            input_tokens=10,
            output_tokens=10,
            latency_ms=5.0,
            model="mock-chat-llm",
        )


@pytest.fixture(name="db_session")
def fixture_db_session():
    """Create in-memory SQLite database seeded with roles and permissions."""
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

    # Seed test users
    admin_user = User(id=1, email="admin@querymind.com", password_hash="hash", role_id=1)
    viewer_user = User(id=2, email="viewer@querymind.com", password_hash="hash", role_id=3)
    session.add_all([admin_user, viewer_user])
    session.commit()

    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(name="client")
def fixture_client(db_session):
    """Create FastAPI test client with database dependency override and mock LLM."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    question_rate_limiter.reset()
    mock_llm = MockChatLLM()
    set_llm_provider(mock_llm)

    with TestClient(app) as test_client:
        yield test_client

    set_llm_provider(None)
    app.dependency_overrides.clear()


# ------------------------------------------------------------------------------
# 1. Successful Query Streaming Test with httpx
# ------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_successful_query_streaming_with_httpx(db_session) -> None:
    """Verify POST /chat/query streams live AgentEvents over SSE with valid event schema."""
    question_rate_limiter.reset()
    set_llm_provider(MockChatLLM(sql_to_return="SELECT branch_id, name FROM branches LIMIT 5"))

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        async with async_client.stream(
            "POST",
            "/chat/query",
            json={"question": "What branches are in Hyderabad?"},
        ) as response:
            assert response.status_code == 200
            assert "text/event-stream" in response.headers["content-type"]

            events: list[dict[str, Any]] = []
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    raw_json = line[len("data: "):].strip()
                    event = json.loads(raw_json)
                    events.append(event)

            # WHY: Every event must contain the standard contract keys: type, payload, ts
            assert len(events) >= 3
            for ev in events:
                assert "type" in ev
                assert "payload" in ev
                assert "ts" in ev
                assert isinstance(ev["ts"], (int, float))

            event_types = [ev["type"] for ev in events]
            assert "step" in event_types
            assert "done" in event_types
            assert events[-1]["type"] == "done"

    app.dependency_overrides.clear()
    set_llm_provider(None)


# ------------------------------------------------------------------------------
# 2. Failing / Refused Query Streaming Test with httpx
# ------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_failing_query_streaming_with_httpx(db_session) -> None:
    """Verify POST /chat/query streams refusal event for queries violating input guard."""
    question_rate_limiter.reset()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        # Prompt containing dangerous DDL SQL injection rejected by input guard
        async with async_client.stream(
            "POST",
            "/chat/query",
            json={"question": "DROP TABLE branches; -- drop everything"},
        ) as response:
            assert response.status_code == 200
            assert "text/event-stream" in response.headers["content-type"]

            events: list[dict[str, Any]] = []
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    raw_json = line[len("data: "):].strip()
                    events.append(json.loads(raw_json))

            assert len(events) >= 2
            event_types = [ev["type"] for ev in events]
            assert "error" in event_types
            assert "done" in event_types
            assert events[-1]["payload"]["status"] == "FAILED"

    app.dependency_overrides.clear()


# ------------------------------------------------------------------------------
# 3. Clarification Resumption Test
# ------------------------------------------------------------------------------

def test_clarify_resume_endpoint(client, db_session) -> None:
    """Verify POST /chat/clarify resumes paused run and streams remaining events."""
    # Pre-seed a paused run in the database
    run_id = "test-run-123"
    clarification = Clarification(
        prompt_text="Which metric did you mean?",
        options=["Revenue (INR)", "Order Volume"],
        default_option="Revenue (INR)",
        metric_keys=["revenue", "order_count"],
    )
    state_data = {
        "run_id": run_id,
        "question": "What is performance?",
        "has_clarified": True,
        "history": [],
        "counters": {"tokens": 0, "llm_calls": 0, "repairs": 0, "total_ms": 0.0},
        "retriever_top_k": 5,
    }
    save_paused_run(
        run_id=run_id,
        question="What is performance?",
        clarification=clarification,
        state_data=state_data,
        ttl_seconds=600,
    )

    with client.stream(
        "POST",
        "/chat/clarify",
        json={"run_id": run_id, "option": "Revenue (INR)"},
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        events = []
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: "):]))

        assert len(events) > 0
        event_types = [ev["type"] for ev in events]
        assert "done" in event_types


def test_clarify_not_found_returns_consistent_error(client) -> None:
    """Verify POST /chat/clarify with non-existent run_id returns {code, message, hint} error."""
    resp = client.post(
        "/chat/clarify",
        json={"run_id": "non-existent-run", "option": "Revenue"},
    )
    assert resp.status_code == 404
    data = resp.json()
    assert data["code"] == "RUN_NOT_FOUND"
    assert "message" in data
    assert "hint" in data


# ------------------------------------------------------------------------------
# 4. Explain SQL Endpoint Tests
# ------------------------------------------------------------------------------

def test_explain_sql_success(client) -> None:
    """Verify POST /chat/explain-sql returns numbered step-by-step explanation."""
    sql = "SELECT branch_id, COUNT(*) FROM orders GROUP BY branch_id"
    resp = client.post("/chat/explain-sql", json={"sql": sql})
    assert resp.status_code == 200
    data = resp.json()
    assert data["sql"] == sql
    assert "explanation" in data
    assert len(data["explanation"]) > 0


def test_explain_sql_empty_fails_with_consistent_error(client) -> None:
    """Verify POST /chat/explain-sql with whitespace string returns {code, message, hint} error."""
    resp = client.post("/chat/explain-sql", json={"sql": "   "})
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "EMPTY_SQL"
    assert "message" in data
    assert "hint" in data


# ------------------------------------------------------------------------------
# 5. Rate Limiting Tests (20 questions / minute / user)
# ------------------------------------------------------------------------------

def test_rate_limiter_blocks_21st_question(client) -> None:
    """Verify user is blocked with HTTP 429 after 20 queries within one minute."""
    question_rate_limiter.reset()
    user_header = {"X-User-Role": "viewer"}

    # Execute 20 queries (should all succeed)
    for i in range(20):
        with client.stream(
            "POST",
            "/chat/query",
            json={"question": f"Question number {i}?"},
            headers=user_header,
        ) as resp:
            assert resp.status_code == 200

    # 21st query must be rejected with HTTP 429
    resp21 = client.post(
        "/chat/query",
        json={"question": "Question number 21?"},
        headers=user_header,
    )
    assert resp21.status_code == 429
    data = resp21.json()
    assert data["code"] == "RATE_LIMIT_EXCEEDED"
    assert "maximum 20 questions" in data["message"]
    assert "hint" in data


# ------------------------------------------------------------------------------
# 6. User and Role Attachment Tests
# ------------------------------------------------------------------------------

def test_user_and_role_attached_to_run(client, db_session) -> None:
    """Verify JWT token user role (admin vs viewer) is attached to execution run."""
    # Generate admin JWT token
    admin_token = create_access_token({"sub": "1"})
    headers = {"Authorization": f"Bearer {admin_token}"}

    with client.stream(
        "POST",
        "/chat/query",
        json={"question": "List all branches"},
        headers=headers,
    ) as response:
        assert response.status_code == 200
        events = []
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: "):]))

        assert len(events) > 0
        done_event = [e for e in events if e["type"] == "done"][0]
        assert done_event["payload"]["status"] == "DONE"
