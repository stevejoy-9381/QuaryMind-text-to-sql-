"""CSV export and shared read-only report link API router.

Endpoints:
- GET /export/{message_id}.csv: Stream CSV with UTF-8 BOM for Excel compatibility.
- POST /share/{message_id}: Generate random 32-character 7-day shareable token.
- POST /share/{token}/revoke or DELETE /share/{token}: Revoke shared report link.
- GET /r/{token}: Public read-only report view without user data or forbidden fields.
"""

import codecs
import csv
from datetime import datetime, timedelta, timezone
import io
import secrets
from typing import Any, AsyncGenerator, Generator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Session, relationship

from app.api.auth import UserResponse, get_current_user, oauth2_scheme
from app.core.security import decode_access_token
from app.db.executor import execute_sql
from app.db.models import Base, Conversation, Message, User
from app.db.session import get_db

router = APIRouter(tags=["export"])


# ------------------------------------------------------------------------------
# SharedReport SQLAlchemy Model
# ------------------------------------------------------------------------------

class SharedReport(Base):
    """Shared read-only report link record with 7-day expiry and revocation."""
    __tablename__ = "shared_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token = Column(String(32), unique=True, nullable=False, index=True)
    message_id = Column(Integer, ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_role = Column(String(50), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    message = relationship("Message")
    user = relationship("User")


# ------------------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------------------

class ShareResponse(BaseModel):
    """Shareable link response payload."""
    token: str
    url: str
    expires_at: str


class SharedReportDetail(BaseModel):
    """Public read-only report representation without user metadata."""
    question: str
    sql: Optional[str] = None
    table: dict[str, Any]
    chart_spec: Optional[dict[str, Any]] = None
    explanation: Optional[str] = None


# Customer personal fields to exclude for non-admin shared reports
CUSTOMER_PERSONAL_FIELDS: set[str] = {"email", "phone"}


# ------------------------------------------------------------------------------
# Optional Auth Dependency for Export
# ------------------------------------------------------------------------------

def get_optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[UserResponse]:
    """Extract authenticated user if bearer token is present, else return None."""
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if user_id:
            user = db.query(User).filter(User.id == int(user_id)).first()
            if user:
                role_name = user.role.name if user.role else "viewer"
                return UserResponse(
                    id=user.id,
                    email=user.email,
                    role=role_name,
                    created_at=user.created_at,
                )
    except Exception:
        pass
    return None


# ------------------------------------------------------------------------------
# 1. GET /export/{message_id}.csv
# ------------------------------------------------------------------------------

@router.get("/export/{message_id}.csv")
def export_csv(
    message_id: int,
    full: bool = Query(False, description="Re-run query for full result set using executor limits"),
    current_user: Optional[UserResponse] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream CSV formatted with UTF-8 BOM for seamless opening in Microsoft Excel."""
    msg = db.query(Message).filter(Message.id == message_id).first()
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "MESSAGE_NOT_FOUND",
                "message": f"Execution message '{message_id}' not found.",
                "hint": "Check the message ID and try again.",
            },
        )

    # Enforce ownership check if user context is available
    if current_user and hasattr(current_user, "role") and current_user.role != "admin":
        conv = db.query(Conversation).filter(Conversation.id == msg.conversation_id).first()
        if conv and conv.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN",
                    "message": "You do not have permission to export this result.",
                    "hint": "You can only export queries from your own conversations.",
                },
            )

    columns: list[str] = []
    rows: list[list[Any]] = []

    # Option to re-run full set through executor with strict safety limits
    should_run_full = (full is True) if isinstance(full, bool) else (getattr(full, "default", False) is True)
    if should_run_full and msg.sql:
        # WHY: Full set re-run must go strictly through execute_sql enforcing read-only role and row capping
        exec_res = execute_sql(msg.sql)
        if hasattr(exec_res, "columns") and hasattr(exec_res, "rows"):
            columns = [c["name"] if isinstance(c, dict) else str(c) for c in exec_res.columns]
            rows = exec_res.rows
    elif msg.result_summary:
        summary_cols = msg.result_summary.get("columns", [])
        columns = [c["name"] if isinstance(c, dict) else str(c) for c in summary_cols]
        sample = msg.result_summary.get("sample_rows", [])
        # Format sample rows into list of values
        for r in sample:
            if isinstance(r, dict):
                rows.append([r.get(c, "") for c in columns])
            elif isinstance(r, (list, tuple)):
                rows.append(list(r))

    def csv_generator() -> Generator[bytes, None, None]:
        """Yield UTF-8 BOM followed by CSV rows."""
        # WHY: UTF-8 BOM (\xef\xbb\xbf) ensures Excel correctly renders unicode characters without garbling
        yield codecs.BOM_UTF8

        output = io.StringIO()
        writer = csv.writer(output)

        if columns:
            writer.writerow(columns)
            yield output.getvalue().encode("utf-8")
            output.seek(0)
            output.truncate(0)

        for row in rows:
            writer.writerow(row)
            yield output.getvalue().encode("utf-8")
            output.seek(0)
            output.truncate(0)

    filename = f"export_{message_id}.csv"
    return StreamingResponse(
        csv_generator(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ------------------------------------------------------------------------------
# 2. POST /share/{message_id}
# ------------------------------------------------------------------------------

@router.post("/share/{message_id}", response_model=ShareResponse, status_code=status.HTTP_201_CREATED)
def create_share_link(
    message_id: int,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareResponse:
    """Create a random 32-character token with 7-day expiry to share read-only report."""
    msg = db.query(Message).filter(Message.id == message_id).first()
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "MESSAGE_NOT_FOUND",
                "message": f"Execution message '{message_id}' not found.",
                "hint": "Check the message ID and try again.",
            },
        )

    # Verify ownership
    conv = db.query(Conversation).filter(Conversation.id == msg.conversation_id).first()
    if current_user.role != "admin":
        if not conv or conv.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN",
                    "message": "You can only share messages from your own conversations.",
                    "hint": "Access denied.",
                },
            )

    # WHY: Exactly 32 hex characters provides 128-bit collision resistance
    token = secrets.token_hex(16)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    shared = SharedReport(
        token=token,
        message_id=message_id,
        created_by_user_id=current_user.id,
        owner_role=current_user.role,
        expires_at=expires_at,
        revoked=False,
    )
    db.add(shared)
    db.commit()
    db.refresh(shared)

    return ShareResponse(
        token=token,
        url=f"/r/{token}",
        expires_at=expires_at.isoformat(),
    )


# ------------------------------------------------------------------------------
# 3. POST /share/{token}/revoke and DELETE /share/{token}
# ------------------------------------------------------------------------------

@router.post("/share/{token}/revoke")
@router.delete("/share/{token}")
def revoke_share_link(
    token: str,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Revoke a shared report link so it is no longer publicly accessible."""
    shared = db.query(SharedReport).filter(SharedReport.token == token).first()
    if not shared:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "LINK_NOT_FOUND",
                "message": f"Shared link with token '{token}' was not found.",
                "hint": "Check the token string.",
            },
        )

    # Only creator or admin can revoke
    if current_user.role != "admin" and shared.created_by_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to revoke this shared link.",
                "hint": "Only the link owner or admin can revoke shared links.",
            },
        )

    shared.revoked = True
    db.commit()
    return {"status": "revoked", "token": token}


# ------------------------------------------------------------------------------
# 4. GET /r/{token}
# ------------------------------------------------------------------------------

@router.get("/r/{token}", response_model=SharedReportDetail)
def get_shared_report(
    token: str,
    db: Session = Depends(get_db),
) -> SharedReportDetail:
    """Return public read-only report view without requiring authentication."""
    shared = db.query(SharedReport).filter(SharedReport.token == token).first()
    if not shared:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "LINK_NOT_FOUND",
                "message": "Shared report link not found.",
                "hint": "Please verify the link URL.",
            },
        )

    if shared.revoked:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={
                "code": "LINK_REVOKED",
                "message": "This shared report link has been revoked by the owner.",
                "hint": "Request an updated share link from the report creator.",
            },
        )

    now = datetime.now(timezone.utc)
    # Normalize expires_at with timezone if needed
    exp = shared.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={
                "code": "LINK_EXPIRED",
                "message": "This shared report link has expired (7-day validity exceeded).",
                "hint": "Ask the report owner to generate a fresh link.",
            },
        )

    msg = db.query(Message).filter(Message.id == shared.message_id).first()
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "MESSAGE_NOT_FOUND",
                "message": "Underlying report message was deleted.",
                "hint": "This report is no longer available.",
            },
        )

    conv = db.query(Conversation).filter(Conversation.id == msg.conversation_id).first()
    question = conv.title if conv else "Shared Analytics Report"

    # Prepare table dictionary from summary
    summary = msg.result_summary or {}
    raw_columns = summary.get("columns", [])
    raw_sample = summary.get("sample_rows", [])

    col_names = [c["name"] if isinstance(c, dict) else str(c) for c in raw_columns]

    # WHY: Prompt prohibits putting customer personal fields (email/phone) in shared reports for non-admin owners
    if shared.owner_role != "admin":
        allowed_indices = [
            i for i, c in enumerate(col_names)
            if c.lower() not in CUSTOMER_PERSONAL_FIELDS
        ]
        filtered_cols = [raw_columns[i] for i in allowed_indices]
        filtered_rows = []
        for r in raw_sample:
            if isinstance(r, dict):
                filtered_rows.append({k: v for k, v in r.items() if k.lower() not in CUSTOMER_PERSONAL_FIELDS})
            elif isinstance(r, (list, tuple)):
                filtered_rows.append([r[i] for i in allowed_indices if i < len(r)])
        table_payload = {
            "columns": filtered_cols,
            "rows": filtered_rows,
            "row_count": len(filtered_rows),
            "truncated": summary.get("truncated", False),
        }
    else:
        table_payload = {
            "columns": raw_columns,
            "rows": raw_sample,
            "row_count": len(raw_sample),
            "truncated": summary.get("truncated", False),
        }

    return SharedReportDetail(
        question=question,
        sql=msg.sql,
        table=table_payload,
        chart_spec=msg.chart_spec,
        explanation=msg.content,
    )
