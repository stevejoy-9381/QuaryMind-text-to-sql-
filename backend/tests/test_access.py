"""Unit and integration tests for role-based access control (RBAC).

Verifies:
1. get_allowed_schema(user) correctly resolves tables and columns for admin, analyst, and viewer.
2. Database role_permissions table integration.
3. Retriever indexing and context generation filters forbidden tables and columns.
4. Validator rejects queries accessing forbidden tables or columns per role.
5. Orchestrator refuses questions needing forbidden data, naming the restricted field and offering alternatives.
6. The same question gives different results or refusal for admin, analyst, and viewer.
"""

from typing import Any
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.llm import LLMProvider, LLMResult
from app.agent.orchestrator import AgentRun
from app.agent.retriever import SemanticRetriever
from app.db.models import Base, Role, RolePermission, User
from app.security.access import (
    TABLE_SCHEMAS,
    build_role_refusal_message,
    check_forbidden_request,
    get_allowed_schema,
    get_restricted_fields,
)
from app.security.validator import validate


class MockLLM(LLMProvider):
    """Predictable mock LLM provider for agent tests."""

    def __init__(self, sql_to_return: str = "SELECT branch_id, name FROM branches LIMIT 10"):
        self.sql_to_return = sql_to_return

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> LLMResult:
        # If SQL generation prompt, return structured JSON with predictable SQL
        if "generate" in system.lower() or "generate" in user.lower() or "schema" in user.lower():
            text = f'{{"sql": "{self.sql_to_return}", "reasoning": "mock reasoning", "assumptions": []}}'
        else:
            text = "Mock explanation."
        return LLMResult(
            text=text,
            input_tokens=10,
            output_tokens=10,
            latency_ms=5.0,
            model="mock-llm",
        )


@pytest.fixture(name="db_session")
def fixture_db_session():
    """Create an in-memory SQLite database seeded with roles and default permissions."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()

    # 1. Seed roles
    roles = [
        Role(id=1, name="admin"),
        Role(id=2, name="analyst"),
        Role(id=3, name="viewer"),
    ]
    session.add_all(roles)
    session.flush()

    # 2. Seed role_permissions defaults
    perms = []
    # Admin sees everything
    for tbl, cols in TABLE_SCHEMAS.items():
        perms.append(RolePermission(role_id=1, table_name=tbl, allowed_columns=cols))

    # Analyst sees all except customers.email and customers.phone
    for tbl, cols in TABLE_SCHEMAS.items():
        if tbl == "customers":
            allowed = [c for c in cols if c not in ("email", "phone")]
        else:
            allowed = list(cols)
        perms.append(RolePermission(role_id=2, table_name=tbl, allowed_columns=allowed))

    # Viewer sees only branches, products, categories, orders, order_items
    viewer_tables = ["branches", "products", "categories", "orders", "order_items"]
    for tbl in viewer_tables:
        perms.append(RolePermission(role_id=3, table_name=tbl, allowed_columns=TABLE_SCHEMAS[tbl]))

    session.add_all(perms)
    session.commit()

    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


# ------------------------------------------------------------------------------
# 1. Schema Permission Tests
# ------------------------------------------------------------------------------

def test_admin_schema_sees_everything(db_session) -> None:
    """Verify admin role has unrestricted access to all 8 tables and all columns."""
    admin_user = User(id=1, email="admin@querymind.com", password_hash="hash", role_id=1)
    allowed_tables, allowed_columns = get_allowed_schema(admin_user, db=db_session)

    assert len(allowed_tables) == 8
    assert "customers" in allowed_tables
    assert "email" in allowed_columns["customers"]
    assert "phone" in allowed_columns["customers"]
    assert "payments" in allowed_tables
    assert "returns" in allowed_tables


def test_analyst_schema_excludes_customer_pii(db_session) -> None:
    """Verify analyst role sees all tables but customers.email and customers.phone are omitted."""
    analyst_user = User(id=2, email="analyst@querymind.com", password_hash="hash", role_id=2)
    allowed_tables, allowed_columns = get_allowed_schema(analyst_user, db=db_session)

    assert len(allowed_tables) == 8
    assert "customers" in allowed_tables
    assert "email" not in allowed_columns["customers"]
    assert "phone" not in allowed_columns["customers"]
    assert "full_name" in allowed_columns["customers"]
    assert "city" in allowed_columns["customers"]
    assert "payments" in allowed_tables


def test_viewer_schema_sees_only_allowed_tables_and_no_customer_columns(db_session) -> None:
    """Verify viewer sees only 5 permitted tables and zero customer columns."""
    viewer_user = User(id=3, email="viewer@querymind.com", password_hash="hash", role_id=3)
    allowed_tables, allowed_columns = get_allowed_schema(viewer_user, db=db_session)

    expected_tables = {"branches", "products", "categories", "orders", "order_items"}
    assert allowed_tables == expected_tables
    assert "customers" not in allowed_tables
    assert "customers" not in allowed_columns
    assert "payments" not in allowed_tables
    assert "returns" not in allowed_tables


def test_default_schema_fallback_without_db() -> None:
    """Verify schema permissions resolve correctly via canonical fallback without database connection."""
    schema_viewer = get_allowed_schema("viewer", db=None)
    assert "customers" not in schema_viewer.allowed_tables
    assert "branches" in schema_viewer.allowed_tables

    schema_analyst = get_allowed_schema("analyst", db=None)
    assert "email" not in schema_analyst.allowed_columns["customers"]
    assert "phone" not in schema_analyst.allowed_columns["customers"]
    assert "full_name" in schema_analyst.allowed_columns["customers"]


# ------------------------------------------------------------------------------
# 2. Retriever RBAC Filtering Tests
# ------------------------------------------------------------------------------

def test_retriever_filters_for_viewer() -> None:
    """Verify SemanticRetriever filters out forbidden tables and columns for viewer."""
    retriever = SemanticRetriever()
    # Query for customer details as viewer
    ctx = retriever.retrieve("Show customer emails and branches", user="viewer")

    # Viewer must not receive customers table or customer columns
    assert "customers" not in ctx.tables
    assert "customers" not in ctx.columns
    for tbl, cols in ctx.columns.items():
        col_names = [c["name"] for c in cols]
        assert "email" not in col_names
        assert "phone" not in col_names


def test_retriever_filters_pii_for_analyst() -> None:
    """Verify SemanticRetriever strips customers.email and phone for analyst."""
    retriever = SemanticRetriever()
    ctx = retriever.retrieve("Show customer names and emails", user="analyst")

    if "customers" in ctx.columns:
        col_names = [c["name"] for c in ctx.columns["customers"]]
        assert "email" not in col_names
        assert "phone" not in col_names


# ------------------------------------------------------------------------------
# 3. Validator RBAC Enforcement Tests
# ------------------------------------------------------------------------------

def test_validator_rejects_customer_email_for_viewer() -> None:
    """Verify SQL attempting to select customers.email as viewer is rejected at validation."""
    viewer_schema = get_allowed_schema("viewer")
    sql = "SELECT email FROM customers"
    res = validate(
        sql,
        allowed_tables=viewer_schema.allowed_tables,
        allowed_columns=viewer_schema.allowed_columns,
    )
    assert not res.ok
    assert any("not in the allowed tables list" in r or "not allowed" in r for r in res.reasons)


def test_validator_rejects_customer_email_for_analyst() -> None:
    """Verify SQL selecting customers.email is rejected at validation for analyst."""
    analyst_schema = get_allowed_schema("analyst")
    sql = "SELECT full_name, email FROM customers"
    res = validate(
        sql,
        allowed_tables=analyst_schema.allowed_tables,
        allowed_columns=analyst_schema.allowed_columns,
    )
    assert not res.ok
    assert any("email" in r for r in res.reasons)


def test_validator_allows_customer_email_for_admin() -> None:
    """Verify SQL selecting customers.email passes validation for admin."""
    admin_schema = get_allowed_schema("admin")
    sql = "SELECT full_name, email FROM customers"
    res = validate(
        sql,
        allowed_tables=admin_schema.allowed_tables,
        allowed_columns=admin_schema.allowed_columns,
    )
    assert res.ok


# ------------------------------------------------------------------------------
# 4. Orchestrator Role-Based Refusal Tests
# ------------------------------------------------------------------------------

def test_orchestrator_refuses_viewer_forbidden_email_question() -> None:
    """Verify agent immediately refuses customer email inquiry for viewer with descriptive alternative."""
    run = AgentRun(
        question="What are our customer emails?",
        user="viewer",
        provider=MockLLM(),
    )
    events = list(run.run())

    # Find explanation event
    explanation_events = [e for e in events if e.type == "explanation"]
    assert len(explanation_events) > 0
    refusal_text = explanation_events[0].payload.get("explanation", "")

    # Check refusal message structure
    assert "viewer" in refusal_text
    assert "customers.email" in refusal_text
    assert "As an allowed alternative" in refusal_text


def test_orchestrator_refuses_analyst_forbidden_phone_question() -> None:
    """Verify agent refuses customer phone inquiry for analyst naming restricted field."""
    run = AgentRun(
        question="List all customer mobile phone numbers",
        user="analyst",
        provider=MockLLM(),
    )
    events = list(run.run())

    explanation_events = [e for e in events if e.type == "explanation"]
    assert len(explanation_events) > 0
    refusal_text = explanation_events[0].payload.get("explanation", "")

    assert "analyst" in refusal_text
    assert "customers.phone" in refusal_text
    assert "alternative" in refusal_text.lower()


def test_same_question_admin_vs_viewer_behavior() -> None:
    """Verify the same question yields different outcomes (refusal vs processing) for viewer vs admin."""
    question = "Show customer emails"

    # Viewer run -> refused
    viewer_run = AgentRun(question=question, user="viewer", provider=MockLLM())
    viewer_events = list(viewer_run.run())
    viewer_refusal = [e for e in viewer_events if e.payload.get("step") == "REFUSED"]
    assert len(viewer_refusal) > 0

    # Admin run -> not refused
    admin_run = AgentRun(
        question=question,
        user="admin",
        provider=MockLLM(sql_to_return="SELECT email FROM customers LIMIT 10"),
    )
    admin_events = list(admin_run.run())
    admin_refusal = [e for e in admin_events if e.payload.get("step") == "REFUSED"]
    assert len(admin_refusal) == 0


def test_orchestrator_catches_unauthorized_sql_at_validation() -> None:
    """Verify orchestrator halts with refusal when LLM produces SQL selecting customers.email for viewer."""
    # LLM returns SQL that selects customers.email for a query about store performance
    bad_sql_provider = MockLLM(sql_to_return="SELECT customers.email FROM customers")
    run = AgentRun(
        question="What was store performance yesterday?",
        user="viewer",
        provider=bad_sql_provider,
    )
    events = list(run.run())

    # Should catch via validator and emit explanation with role restriction
    error_events = [e for e in events if e.type == "error"]
    assert len(error_events) > 0
    refusal_message = error_events[0].payload.get("message", "")
    assert "viewer" in refusal_message
    assert "cannot access the restricted field" in refusal_message
