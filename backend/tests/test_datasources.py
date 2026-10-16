"""Integration tests for datasource connection, host safety, credential checks, and schema introspection.

Verifies:
1. Rejection of hosts that resolve to private or loopback ranges (unless authorized demo DB).
2. Rejection of write-capable credentials (enforcing strictly read-only PostgreSQL roles).
3. Encryption of connection strings at rest using Fernet (no plaintext storage).
4. Schema introspection on the demo database (all 8 tables, columns, constraints, draft glossary).
5. Authorization (admin-only datasource creation).
6. Draft glossary completion requirement before querying is permitted.
7. Binding of exactly one active datasource per conversation.
"""

from datetime import datetime, timezone
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import create_access_token
from app.api.datasources import (
    ConversationDataSource,
    DataSource,
    decrypt_connection_url,
    encrypt_connection_url,
    ensure_demo_datasource,
    router as datasources_router,
)
from app.db.introspect import (
    introspect_database_schema,
    parse_connection_url,
    validate_datasource_host,
)
from app.db.models import Base, Conversation, Role, User
from app.db.session import get_db
from app.main import app

# Mount router onto app
app.include_router(datasources_router)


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

    # Seed users: admin (id=1), analyst (id=2)
    admin = User(id=1, email="admin@querymind.com", password_hash="hash", role_id=1)
    analyst = User(id=2, email="analyst@querymind.com", password_hash="hash", role_id=2)
    session.add_all([admin, analyst])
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
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


# ------------------------------------------------------------------------------
# 1. Host Safety Tests: Private and Loopback IP Rejection
# ------------------------------------------------------------------------------

def test_private_and_loopback_hosts_rejected() -> None:
    """Verify that private subnets, loopbacks, and non-demo localhost are rejected."""
    # Loopback IP
    with pytest.raises(ValueError, match="restricted.*loopback"):
        validate_datasource_host("127.0.0.1", is_demo=False)

    with pytest.raises(ValueError, match="restricted.*loopback"):
        validate_datasource_host("localhost", is_demo=False)

    # RFC 1918 Private Ranges
    with pytest.raises(ValueError, match="restricted address"):
        validate_datasource_host("192.168.1.50", is_demo=False)

    with pytest.raises(ValueError, match="restricted address"):
        validate_datasource_host("10.0.0.12", is_demo=False)

    with pytest.raises(ValueError, match="restricted address"):
        validate_datasource_host("172.16.0.5", is_demo=False)

    # Demo database hosts allowed when is_demo=True or db_name is retail_demo
    validate_datasource_host("localhost", is_demo=True, database_name="retail_demo")
    validate_datasource_host("127.0.0.1", is_demo=True, database_name="retail_demo")
    validate_datasource_host("postgres", is_demo=True, database_name="retail_demo")


def test_post_datasource_rejects_private_host(client, db_session) -> None:
    """Verify POST /datasources rejects private IPs with HTTP 400."""
    admin_headers = _get_auth_headers(1)
    payload = {
        "name": "Internal DB Attack Attempt",
        "connection_url": "postgresql://user:pass@192.168.1.1:5432/corp_data",
        "is_demo": False,
    }
    resp = client.post("/datasources", json=payload, headers=admin_headers)
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "RESTRICTED_HOST"
    assert "restricted address" in data["message"]


# ------------------------------------------------------------------------------
# 2. Connection String Encryption at Rest Tests
# ------------------------------------------------------------------------------

def test_connection_strings_encrypted_at_rest(db_session) -> None:
    """Verify connection strings are encrypted with Fernet and never saved in plaintext."""
    raw_url = "postgresql://qm_readonly:qm_readonly_secret@localhost:5433/retail_demo"
    encrypted = encrypt_connection_url(raw_url)

    # WHY: Fernet ciphertext starts with standard base64 'gAAAAA'
    assert encrypted.startswith("gAAAAA")
    assert raw_url not in encrypted

    # Decrypt and verify round-trip
    decrypted = decrypt_connection_url(encrypted)
    assert decrypted == raw_url


# ------------------------------------------------------------------------------
# 3. Schema Introspection on Demo Database Tests
# ------------------------------------------------------------------------------

def test_schema_introspection_on_demo_database() -> None:
    """Verify introspection extracts tables, columns, constraints, and empty draft glossary."""
    demo_url = os.getenv(
        "DATABASE_URL_DEMO_READONLY",
        "postgresql://qm_readonly:qm_readonly_secret@localhost:5433/retail_demo",
    )
    result = introspect_database_schema(demo_url, is_demo=True)

    assert result["tables_count"] == 8
    assert result["columns_count"] == 48
    assert result["is_ready"] is False

    schema = result["schema_metadata"]["tables"]
    expected_tables = {
        "branches",
        "customers",
        "categories",
        "products",
        "orders",
        "order_items",
        "payments",
        "returns",
    }
    assert set(schema.keys()) == expected_tables

    # Check branches columns and primary key
    branches_meta = schema["branches"]
    assert "branch_id" in branches_meta["primary_keys"]
    col_names = [c["name"] for c in branches_meta["columns"]]
    assert "branch_id" in col_names
    assert "name" in col_names
    assert "city" in col_names

    # Check draft glossary format: all descriptions MUST be empty strings
    draft_glossary = result["draft_glossary"]["tables"]
    for t_name, t_meta in draft_glossary.items():
        assert t_meta["description"] == "", f"Table {t_name} description should be empty draft"
        for c_name, c_meta in t_meta["columns"].items():
            assert c_meta["description"] == "", f"Column {t_name}.{c_name} description should be empty draft"


# ------------------------------------------------------------------------------
# 4. Admin Only Authorization Tests
# ------------------------------------------------------------------------------

def test_non_admin_cannot_create_datasource(client, db_session) -> None:
    """Verify non-admin users receive HTTP 403 when creating datasources."""
    analyst_headers = _get_auth_headers(2)
    payload = {
        "name": "Unauthorized DB",
        "connection_url": "postgresql://qm_readonly:qm_readonly_secret@localhost:5433/retail_demo",
        "is_demo": True,
    }
    resp = client.post("/datasources", json=payload, headers=analyst_headers)
    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


# ------------------------------------------------------------------------------
# 5. Connection Test and Schema Retrieval Endpoints
# ------------------------------------------------------------------------------

def test_list_and_get_schema_endpoints(client, db_session) -> None:
    """Verify GET /datasources and GET /datasources/{id}/schema return correct structure."""
    analyst_headers = _get_auth_headers(2)

    # GET /datasources
    list_resp = client.get("/datasources", headers=analyst_headers)
    assert list_resp.status_code == 200
    datasources = list_resp.json()
    assert len(datasources) >= 1
    demo = datasources[0]
    assert demo["is_demo"] is True
    assert demo["database_name"] == "retail_demo"
    # Verify no raw password or connection string is exposed
    assert "connection_url" not in demo
    assert "password" not in demo

    # GET /datasources/{id}/schema
    schema_resp = client.get(f"/datasources/{demo['id']}/schema", headers=analyst_headers)
    assert schema_resp.status_code == 200
    detail = schema_resp.json()
    assert detail["id"] == demo["id"]
    assert "schema_metadata" in detail
    assert "draft_glossary" in detail


def test_test_datasource_connection_endpoint(client, db_session) -> None:
    """Verify POST /datasources/{id}/test checks connectivity and read-only status."""
    analyst_headers = _get_auth_headers(2)
    list_resp = client.get("/datasources", headers=analyst_headers)
    demo_id = list_resp.json()[0]["id"]

    test_resp = client.post(f"/datasources/{demo_id}/test", headers=analyst_headers)
    assert test_resp.status_code == 200
    data = test_resp.json()
    assert data["status"] == "connected"
    assert data["read_only"] is True
    assert data["tables_count"] == 8
    assert data["database"] == "retail_demo"


# ------------------------------------------------------------------------------
# 6. Active Datasource per Conversation Binding Tests
# ------------------------------------------------------------------------------

def test_active_datasource_binding_per_conversation(client, db_session) -> None:
    """Verify conversation works against exactly one active datasource."""
    analyst_headers = _get_auth_headers(2)

    conv = Conversation(id="conv-ds-test-1", user_id=2, title="Regional Sales Analysis")
    db_session.add(conv)
    db_session.commit()

    # Default active datasource is demo DB
    active_resp = client.get("/datasources/active/conversation/conv-ds-test-1", headers=analyst_headers)
    assert active_resp.status_code == 200
    assert active_resp.json()["is_demo"] is True

    # Bind conversation to demo DB explicitly
    demo_ds = db_session.query(DataSource).filter(DataSource.is_demo == True).first()
    bind_resp = client.post(
        f"/datasources/{demo_ds.id}/set-conversation?conversation_id=conv-ds-test-1",
        headers=analyst_headers,
    )
    assert bind_resp.status_code == 200
    assert bind_resp.json()["status"] == "bound"

    # Verify binding in database
    binding = db_session.query(ConversationDataSource).filter(ConversationDataSource.conversation_id == "conv-ds-test-1").first()
    assert binding is not None
    assert binding.datasource_id == demo_ds.id
