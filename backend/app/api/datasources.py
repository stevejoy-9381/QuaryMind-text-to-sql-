"""Datasource management, secure credential encryption, introspection, and conversation binding.

Key features:
1. Connection strings encrypted at rest using Fernet with key from DATASOURCE_KEY.
2. Prohibits plain-text storage of connection credentials.
3. Prohibits write-capable credentials (strictly verifies read-only role).
4. Rejects hosts resolving to private or loopback ranges (unless authorized demo DB).
5. 5-second connection timeout enforced on all connections.
6. Schema introspection and draft glossary generation.
7. Ensures conversations bind to exactly one active datasource.
"""

import base64
from datetime import datetime, timezone
import hashlib
import os
import time
from typing import Any, Optional
import urllib.parse

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
import psycopg
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Session, relationship

from app.api.auth import UserResponse, get_current_user
from app.db.introspect import (
    introspect_database_schema,
    parse_connection_url,
    validate_datasource_host,
    verify_readonly_credentials,
)
from app.db.models import Base, Conversation, User
from app.db.session import get_db

router = APIRouter(prefix="/datasources", tags=["datasources"])


# ------------------------------------------------------------------------------
# Encryption Helpers (Fernet with DATASOURCE_KEY)
# ------------------------------------------------------------------------------

def get_fernet() -> Fernet:
    """Derive a valid 32-byte URL-safe base64 Fernet key from DATASOURCE_KEY."""
    raw_key = os.getenv("DATASOURCE_KEY", "")
    if not raw_key:
        # Fallback key for deterministic test/development execution
        raw_key = "QueryMindDemoDatasourceDefaultKey32BytesLong="

    key_bytes = raw_key.encode("utf-8") if isinstance(raw_key, str) else raw_key
    try:
        return Fernet(key_bytes)
    except Exception:
        # Derive 32-byte key via SHA-256 for non-base64 passphrases
        derived = base64.urlsafe_b64encode(hashlib.sha256(key_bytes).digest())
        return Fernet(derived)


def encrypt_connection_url(url: str) -> str:
    """Encrypt connection URL at rest using Fernet."""
    f = get_fernet()
    return f.encrypt(url.encode("utf-8")).decode("utf-8")


def decrypt_connection_url(encrypted: str) -> str:
    """Decrypt stored connection URL using Fernet."""
    f = get_fernet()
    return f.decrypt(encrypted.encode("utf-8")).decode("utf-8")


# ------------------------------------------------------------------------------
# SQLAlchemy Models
# ------------------------------------------------------------------------------

class DataSource(Base):
    """Database record for connected external or demo datasources."""
    __tablename__ = "datasources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    connection_url_encrypted = Column(Text, nullable=False)
    host = Column(String(255), nullable=False)
    port = Column(Integer, default=5432, nullable=False)
    database_name = Column(String(255), nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False, index=True)
    status = Column(String(50), default="draft", nullable=False)  # 'draft', 'ready', 'failed'
    draft_glossary = Column(JSON, nullable=True)
    schema_metadata = Column(JSON, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    creator = relationship("User", foreign_keys=[created_by_user_id])


class ConversationDataSource(Base):
    """Ensures each conversation works against exactly one active datasource."""
    __tablename__ = "conversation_datasources"

    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True)
    datasource_id = Column(Integer, ForeignKey("datasources.id", ondelete="CASCADE"), nullable=False)
    set_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    datasource = relationship("DataSource")


# ------------------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------------------

class DataSourceCreate(BaseModel):
    """Input payload for registering a new datasource."""
    name: str = Field(..., min_length=1, max_length=255, description="Friendly datasource display name")
    connection_url: str = Field(..., min_length=10, description="Read-only PostgreSQL connection URL")
    is_demo: bool = Field(False, description="Whether this is the internal demo database")


class DataSourceResponse(BaseModel):
    """Safe datasource metadata schema omitting sensitive credentials."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    host: str
    port: int
    database_name: str
    is_demo: bool
    status: str
    can_query: bool
    tables_count: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class DataSourceDetail(BaseModel):
    """Detailed datasource schema including introspected schema and draft glossary."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    host: str
    port: int
    database_name: str
    is_demo: bool
    status: str
    can_query: bool
    tables_count: Optional[int] = None
    schema_metadata: Optional[dict[str, Any]] = None
    draft_glossary: Optional[dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime


class TestConnectionResponse(BaseModel):
    """Result of connection and read-only privilege verification."""
    status: str
    latency_ms: float
    read_only: bool
    tables_count: int
    database: str


class GlossaryUpdateRequest(BaseModel):
    """Payload for updating draft glossary descriptions."""
    draft_glossary: dict[str, Any]


class RawConnectionTestRequest(BaseModel):
    """Payload for testing connection credentials before saving."""
    connection_url: str = Field(..., min_length=10, description="Read-only PostgreSQL connection URL")
    is_demo: bool = Field(False, description="Whether this is the internal demo database")


# ------------------------------------------------------------------------------
# Helper Utilities
# ------------------------------------------------------------------------------

def is_glossary_complete(glossary: Optional[dict[str, Any]]) -> bool:
    """Check if all table and column descriptions in glossary are filled."""
    if not glossary or not isinstance(glossary, dict):
        return False
    tables = glossary.get("tables", {})
    if not tables:
        return False

    for t_name, t_meta in tables.items():
        # Table description must not be empty
        desc = t_meta.get("description", "")
        if not desc or not desc.strip():
            return False
        cols = t_meta.get("columns", {})
        if not cols:
            return False
        for c_name, c_meta in cols.items():
            c_desc = c_meta.get("description", "")
            if not c_desc or not c_desc.strip():
                return False

    return True


def ensure_demo_datasource(db: Session) -> DataSource:
    """Ensure Charminar Mart demo database is registered in datasources table."""
    demo_ds = db.query(DataSource).filter(DataSource.is_demo == True).first()
    if demo_ds:
        return demo_ds

    demo_url = os.getenv(
        "DATABASE_URL_DEMO_READONLY",
        "postgresql://qm_readonly:qm_readonly_secret@localhost:5433/retail_demo",
    )
    parsed = parse_connection_url(demo_url)

    # Introspect demo schema
    try:
        introspect_res = introspect_database_schema(demo_url, is_demo=True)
        schema_metadata = introspect_res["schema_metadata"]
        draft_glossary = introspect_res["draft_glossary"]
    except Exception:
        schema_metadata = {}
        draft_glossary = {}

    demo_ds = DataSource(
        name="Charminar Mart Demo",
        connection_url_encrypted=encrypt_connection_url(demo_url),
        host=parsed["host"],
        port=parsed["port"],
        database_name=parsed["database"] or "retail_demo",
        is_demo=True,
        status="ready",  # Demo DB is pre-annotated and ready out of the box
        schema_metadata=schema_metadata,
        draft_glossary=draft_glossary,
    )
    db.add(demo_ds)
    db.commit()
    db.refresh(demo_ds)
    return demo_ds


# ------------------------------------------------------------------------------
# 1. GET /datasources
# ------------------------------------------------------------------------------

@router.get("", response_model=list[DataSourceResponse])
def list_datasources(
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DataSourceResponse]:
    """List available datasources (credentials are never exposed)."""
    ensure_demo_datasource(db)
    items = db.query(DataSource).order_by(DataSource.is_demo.desc(), DataSource.id.asc()).all()

    results: list[DataSourceResponse] = []
    for ds in items:
        can_query = ds.is_demo or (ds.status == "ready" and is_glossary_complete(ds.draft_glossary))
        t_count = len(ds.schema_metadata.get("tables", {})) if ds.schema_metadata and isinstance(ds.schema_metadata, dict) and "tables" in ds.schema_metadata else 0
        results.append(
            DataSourceResponse(
                id=ds.id,
                name=ds.name,
                host=ds.host,
                port=ds.port,
                database_name=ds.database_name,
                is_demo=ds.is_demo,
                status=ds.status,
                can_query=can_query,
                tables_count=t_count,
                created_at=ds.created_at,
                updated_at=ds.updated_at,
            )
        )
    return results


# ------------------------------------------------------------------------------
# 2. POST /datasources (admin only)
# ------------------------------------------------------------------------------

@router.post("", response_model=DataSourceDetail, status_code=status.HTTP_201_CREATED)
def create_datasource(
    payload: DataSourceCreate,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DataSourceDetail:
    """Connect a new read-only PostgreSQL datasource (Admin only).
    
    Validates:
    - Admin authorization.
    - Host cannot resolve to private/loopback ranges.
    - 5-second connect timeout.
    - User must have strictly read-only credentials.
    - Extracts schema and generates empty draft glossary.
    - Encrypts connection string at rest.
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "Only administrators can configure external datasources.",
                "hint": "Contact an admin to add new database connections.",
            },
        )

    parsed = parse_connection_url(payload.connection_url)

    # 1. Validate host safety
    try:
        validate_datasource_host(parsed["host"], is_demo=payload.is_demo, database_name=parsed["database"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "RESTRICTED_HOST",
                "message": str(exc),
                "hint": "Custom datasources cannot target internal or loopback IP ranges.",
            },
        ) from exc

    # 2. Introspect schema and verify read-only credentials
    try:
        introspect_res = introspect_database_schema(
            payload.connection_url,
            is_demo=payload.is_demo,
            connect_timeout_seconds=5,
        )
    except ConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "CONNECTION_FAILED",
                "message": f"Failed to connect to database within 5 seconds: {exc}",
                "hint": "Check host, port, credentials, and network firewall rules.",
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "WRITE_CAPABLE_CREDENTIALS_REJECTED",
                "message": str(exc),
                "hint": "Credentials must be strictly read-only with no write or administrative permissions.",
            },
        ) from exc

    # 3. Encrypt connection string at rest
    encrypted_url = encrypt_connection_url(payload.connection_url)

    ds = DataSource(
        name=payload.name,
        connection_url_encrypted=encrypted_url,
        host=parsed["host"],
        port=parsed["port"],
        database_name=parsed["database"],
        is_demo=payload.is_demo,
        status="draft",  # Newly connected datasources require admin glossary completion
        schema_metadata=introspect_res["schema_metadata"],
        draft_glossary=introspect_res["draft_glossary"],
        created_by_user_id=current_user.id,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)

    t_count = len(ds.schema_metadata.get("tables", {})) if ds.schema_metadata and isinstance(ds.schema_metadata, dict) and "tables" in ds.schema_metadata else 0
    return DataSourceDetail(
        id=ds.id,
        name=ds.name,
        host=ds.host,
        port=ds.port,
        database_name=ds.database_name,
        is_demo=ds.is_demo,
        status=ds.status,
        can_query=False,  # Admin must fill empty descriptions before querying
        tables_count=t_count,
        schema_metadata=ds.schema_metadata,
        draft_glossary=ds.draft_glossary,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


# ------------------------------------------------------------------------------
# 3. POST /datasources/{id}/test
# ------------------------------------------------------------------------------

@router.post("/{datasource_id}/test", response_model=TestConnectionResponse)
def test_datasource_connection(
    datasource_id: int,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestConnectionResponse:
    """Test connectivity and verify read-only permissions for a configured datasource."""
    ds = db.query(DataSource).filter(DataSource.id == datasource_id).first()
    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "DATASOURCE_NOT_FOUND",
                "message": f"Datasource ID {datasource_id} not found.",
                "hint": "Check datasource ID and try again.",
            },
        )

    # Decrypt connection string
    try:
        decrypted_url = decrypt_connection_url(ds.connection_url_encrypted)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "DECRYPTION_FAILED",
                "message": "Failed to decrypt connection credentials.",
                "hint": "Verify DATASOURCE_KEY configuration.",
            },
        ) from exc

    parsed = parse_connection_url(decrypted_url)
    try:
        validate_datasource_host(parsed["host"], is_demo=ds.is_demo, database_name=ds.database_name)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "RESTRICTED_HOST",
                "message": str(exc),
                "hint": "Host address violated network boundary constraints.",
            },
        ) from exc

    start_time = time.perf_counter()
    try:
        with psycopg.connect(parsed["normalized_url"], connect_timeout=5) as conn:
            # Enforce read-only verification
            verify_readonly_credentials(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")
                tables_count = cur.fetchone()[0]
                cur.execute("SELECT current_database();")
                db_name = cur.fetchone()[0]
    except psycopg.OperationalError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "CONNECTION_FAILED",
                "message": f"Connection test failed: {exc}",
                "hint": "Check database reachability and port.",
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "WRITE_CAPABLE_CREDENTIALS_REJECTED",
                "message": str(exc),
                "hint": "Only read-only roles are allowed.",
            },
        ) from exc

    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    return TestConnectionResponse(
        status="connected",
        latency_ms=latency_ms,
        read_only=True,
        tables_count=tables_count,
        database=db_name,
    )


@router.post("/test-connection", response_model=TestConnectionResponse)
def test_raw_datasource_connection(
    payload: RawConnectionTestRequest,
    current_user: UserResponse = Depends(get_current_user),
) -> TestConnectionResponse:
    """Test raw connection credentials before saving (Admin only)."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "Only administrators can test datasource connections.",
                "hint": "Admin role required.",
            },
        )
    parsed = parse_connection_url(payload.connection_url)
    try:
        validate_datasource_host(parsed["host"], is_demo=payload.is_demo, database_name=parsed["database"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "RESTRICTED_HOST",
                "message": str(exc),
                "hint": "Custom datasources cannot target internal or loopback IP ranges.",
            },
        ) from exc

    start_time = time.perf_counter()
    try:
        with psycopg.connect(parsed["normalized_url"], connect_timeout=5) as conn:
            verify_readonly_credentials(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")
                tables_count = cur.fetchone()[0]
                cur.execute("SELECT current_database();")
                db_name = cur.fetchone()[0]
    except psycopg.OperationalError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "CONNECTION_FAILED",
                "message": f"Connection test failed: {exc}",
                "hint": "Check database reachability, port, and credentials.",
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "WRITE_CAPABLE_CREDENTIALS_REJECTED",
                "message": str(exc),
                "hint": "Only read-only roles are allowed.",
            },
        ) from exc

    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    return TestConnectionResponse(
        status="connected",
        latency_ms=latency_ms,
        read_only=True,
        tables_count=tables_count,
        database=db_name,
    )


# ------------------------------------------------------------------------------
# 4. GET /datasources/{id}/schema
# ------------------------------------------------------------------------------

@router.get("/{datasource_id}/schema", response_model=DataSourceDetail)
def get_datasource_schema(
    datasource_id: int,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DataSourceDetail:
    """Retrieve introspected schema metadata and current glossary for a datasource."""
    ds = db.query(DataSource).filter(DataSource.id == datasource_id).first()
    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "DATASOURCE_NOT_FOUND",
                "message": f"Datasource ID {datasource_id} not found.",
                "hint": "Check datasource ID.",
            },
        )

    can_query = ds.is_demo or (ds.status == "ready" and is_glossary_complete(ds.draft_glossary))
    t_count = len(ds.schema_metadata.get("tables", {})) if ds.schema_metadata and isinstance(ds.schema_metadata, dict) and "tables" in ds.schema_metadata else 0
    return DataSourceDetail(
        id=ds.id,
        name=ds.name,
        host=ds.host,
        port=ds.port,
        database_name=ds.database_name,
        is_demo=ds.is_demo,
        status=ds.status,
        can_query=can_query,
        tables_count=t_count,
        schema_metadata=ds.schema_metadata,
        draft_glossary=ds.draft_glossary,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


# ------------------------------------------------------------------------------
# 5. PUT /datasources/{id}/glossary (admin fills draft descriptions)
# ------------------------------------------------------------------------------

@router.put("/{datasource_id}/glossary", response_model=DataSourceDetail)
def update_datasource_glossary(
    datasource_id: int,
    payload: GlossaryUpdateRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DataSourceDetail:
    """Update draft glossary descriptions. Once all are filled, marks datasource ready."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "Only administrators can update glossary descriptions.",
                "hint": "Glossary editing requires admin role.",
            },
        )

    ds = db.query(DataSource).filter(DataSource.id == datasource_id).first()
    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "DATASOURCE_NOT_FOUND",
                "message": f"Datasource ID {datasource_id} not found.",
                "hint": "Check datasource ID.",
            },
        )

    ds.draft_glossary = payload.draft_glossary
    # Check if all descriptions are now filled
    if is_glossary_complete(payload.draft_glossary):
        ds.status = "ready"
    else:
        ds.status = "draft"

    ds.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ds)

    can_query = ds.is_demo or (ds.status == "ready" and is_glossary_complete(ds.draft_glossary))
    t_count = len(ds.schema_metadata.get("tables", {})) if ds.schema_metadata and isinstance(ds.schema_metadata, dict) and "tables" in ds.schema_metadata else 0
    return DataSourceDetail(
        id=ds.id,
        name=ds.name,
        host=ds.host,
        port=ds.port,
        database_name=ds.database_name,
        is_demo=ds.is_demo,
        status=ds.status,
        can_query=can_query,
        tables_count=t_count,
        schema_metadata=ds.schema_metadata,
        draft_glossary=ds.draft_glossary,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


# ------------------------------------------------------------------------------
# 6. Active Datasource per Conversation
# ------------------------------------------------------------------------------

@router.post("/{datasource_id}/set-conversation")
def set_conversation_datasource(
    datasource_id: int,
    conversation_id: str = Query(..., description="Target conversation ID"),
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Set the active datasource for a conversation (exactly one active per conversation)."""
    # Verify conversation ownership
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "CONVERSATION_NOT_FOUND",
                "message": f"Conversation '{conversation_id}' not found.",
                "hint": "Check conversation ID.",
            },
        )

    if current_user.role != "admin" and conv.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You can only configure datasources for your own conversations.",
                "hint": "Access denied.",
            },
        )

    ds = db.query(DataSource).filter(DataSource.id == datasource_id).first()
    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "DATASOURCE_NOT_FOUND",
                "message": f"Datasource ID {datasource_id} not found.",
                "hint": "Check datasource ID.",
            },
        )

    # Verify datasource readiness
    can_query = ds.is_demo or (ds.status == "ready" and is_glossary_complete(ds.draft_glossary))
    if not can_query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "DATASOURCE_NOT_READY",
                "message": "Cannot bind datasource: draft glossary descriptions must be filled by an admin before querying.",
                "hint": "Complete draft glossary descriptions to activate this datasource.",
            },
        )

    # Upsert single active datasource for the conversation
    binding = db.query(ConversationDataSource).filter(ConversationDataSource.conversation_id == conversation_id).first()
    if binding:
        binding.datasource_id = ds.id
        binding.set_at = datetime.now(timezone.utc)
    else:
        binding = ConversationDataSource(
            conversation_id=conversation_id,
            datasource_id=ds.id,
        )
        db.add(binding)

    db.commit()
    return {
        "status": "bound",
        "conversation_id": conversation_id,
        "datasource_id": ds.id,
        "datasource_name": ds.name,
    }


@router.get("/active/conversation/{conversation_id}", response_model=DataSourceResponse)
def get_conversation_active_datasource(
    conversation_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DataSourceResponse:
    """Retrieve the single active datasource for a conversation (defaults to demo DB)."""
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "CONVERSATION_NOT_FOUND",
                "message": f"Conversation '{conversation_id}' not found.",
                "hint": "Check conversation ID.",
            },
        )

    binding = db.query(ConversationDataSource).filter(ConversationDataSource.conversation_id == conversation_id).first()
    if binding:
        ds = db.query(DataSource).filter(DataSource.id == binding.datasource_id).first()
    else:
        # Default to demo datasource
        ds = ensure_demo_datasource(db)

    if not ds:
        ds = ensure_demo_datasource(db)

    can_query = ds.is_demo or (ds.status == "ready" and is_glossary_complete(ds.draft_glossary))
    return DataSourceResponse(
        id=ds.id,
        name=ds.name,
        host=ds.host,
        port=ds.port,
        database_name=ds.database_name,
        is_demo=ds.is_demo,
        status=ds.status,
        can_query=can_query,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )
