"""Conversation history and saved questions API router.

Endpoints:
- GET /history: Paginated conversation history with optional text search.
- GET /history/{id}: Fetch conversation details and associated execution messages.
- DELETE /history/{id}: Delete a conversation and its messages.
- POST /saved: Pin/save a question for future re-execution.
- GET /saved: List saved questions.
- DELETE /saved/{id}: Delete a saved question.
- POST /saved/{id}/run: Re-run a saved question and stream execution events.
"""

from datetime import datetime, timezone
import json
import math
from typing import Any, Generator, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.agent.llm import GroqProvider, LLMProvider
from app.agent.orchestrator import AgentEvent, AgentRun
from app.api.auth import UserResponse, get_current_user
from app.api.chat import (
    _stream_agent_generator,
    get_llm_provider,
    question_rate_limiter,
)
from app.db.models import Conversation, Message, SavedQuestion, User
from app.db.session import get_db

history_router = APIRouter(prefix="/history", tags=["history"])
saved_router = APIRouter(prefix="/saved", tags=["saved"])


# ------------------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------------------

class MessageResponse(BaseModel):
    """Execution message schema."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: str
    role: str
    content: Optional[str] = None
    sql: Optional[str] = None
    result_summary: Optional[dict[str, Any]] = None
    chart_spec: Optional[dict[str, Any]] = None
    status: str
    tokens: int
    latency_ms: float
    created_at: datetime


class ConversationDetailResponse(BaseModel):
    """Detailed conversation with associated message runs."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: int
    title: str
    created_at: datetime
    messages: list[MessageResponse] = Field(default_factory=list)


class ConversationSummaryResponse(BaseModel):
    """Lightweight conversation metadata for list views."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: int
    title: str
    created_at: datetime
    message_count: int = 0
    status: str = "DONE"
    duration_ms: float = 0.0
    tokens: int = 0


class PaginatedHistoryResponse(BaseModel):
    """Paginated list of conversations."""
    items: list[ConversationSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class SaveQuestionRequest(BaseModel):
    """Payload to save/pin an analytics question."""
    question: str = Field(..., min_length=1, description="Question text to pin")
    label: Optional[str] = Field(None, max_length=255, description="User-friendly descriptive label")


class UpdateSavedQuestionRequest(BaseModel):
    """Payload to update/rename a pinned analytics question."""
    label: Optional[str] = Field(None, max_length=255, description="Updated friendly label")
    question: Optional[str] = Field(None, min_length=1, description="Updated question string")


class SavedQuestionResponse(BaseModel):
    """Pinned question representation."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    question: str
    label: Optional[str] = None
    created_at: datetime


# ------------------------------------------------------------------------------
# Result Summary Truncation Helper (Prompt 21 Step 3)
# ------------------------------------------------------------------------------

def summarize_execution_rows(
    columns: list[Any],
    rows: list[Any],
    row_count: int,
    truncated: bool = False,
    duration_ms: float = 0.0,
) -> dict[str, Any]:
    """Store result summaries only (first 50 rows plus counts), not entire result sets."""
    # WHY: Capping stored rows at 50 prevents database bloat and protects sensitive row caches
    sample = rows[:50] if rows else []
    return {
        "columns": columns,
        "sample_rows": sample,
        "sample_count": len(sample),
        "total_row_count": row_count,
        "truncated": truncated or (len(rows) > 50),
        "duration_ms": duration_ms,
    }


# ------------------------------------------------------------------------------
# History Endpoints
# ------------------------------------------------------------------------------

@history_router.get("", response_model=PaginatedHistoryResponse)
def list_history(
    page: int = Query(1, ge=1, description="Page number starting at 1"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search query matching title or content"),
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedHistoryResponse:
    """Return paginated conversation history filtered by user ownership and search query."""
    query = db.query(Conversation)

    # WHY: Admins can view all history; regular users can access only their own rows
    if current_user.role != "admin":
        query = query.filter(Conversation.user_id == current_user.id)

    if search and search.strip():
        term = f"%{search.strip()}%"
        # Match conversation title or any message content in the conversation
        query = query.filter(
            or_(
                Conversation.title.ilike(term),
                Conversation.messages.any(Message.content.ilike(term)),
                Conversation.messages.any(Message.sql.ilike(term)),
            )
        )

    total = query.count()
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size

    conversations = (
        query.order_by(Conversation.created_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    items = []
    for c in conversations:
        latest_msg = next((m for m in reversed(c.messages) if m.role == "assistant"), None)
        items.append(
            ConversationSummaryResponse(
                id=c.id,
                user_id=c.user_id,
                title=c.title,
                created_at=c.created_at,
                message_count=len(c.messages),
                status=latest_msg.status if latest_msg else "DONE",
                duration_ms=latest_msg.latency_ms if latest_msg else 0.0,
                tokens=latest_msg.tokens if latest_msg else 0,
            )
        )

    return PaginatedHistoryResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@history_router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """Return full conversation details with messages enforcing user isolation."""
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "CONVERSATION_NOT_FOUND",
                "message": f"Conversation '{conversation_id}' was not found.",
                "hint": "Check the conversation ID or start a new query.",
            },
        )

    # WHY: Prevent User A from accessing User B's conversation history
    if current_user.role != "admin" and conv.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to access this conversation.",
                "hint": "You can only view your own conversation history.",
            },
        )

    return ConversationDetailResponse(
        id=conv.id,
        user_id=conv.user_id,
        title=conv.title,
        created_at=conv.created_at,
        messages=[
            MessageResponse(
                id=m.id,
                conversation_id=m.conversation_id,
                role=m.role,
                content=m.content,
                sql=m.sql,
                result_summary=m.result_summary,
                chart_spec=m.chart_spec,
                status=m.status,
                tokens=m.tokens,
                latency_ms=m.latency_ms,
                created_at=m.created_at,
            )
            for m in conv.messages
        ],
    )


@history_router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Delete a conversation and all cascaded messages enforcing user isolation."""
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "CONVERSATION_NOT_FOUND",
                "message": f"Conversation '{conversation_id}' was not found.",
                "hint": "Check the conversation ID and try again.",
            },
        )

    if current_user.role != "admin" and conv.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to delete this conversation.",
                "hint": "You can only delete your own conversations.",
            },
        )

    db.delete(conv)
    db.commit()
    return {"status": "deleted", "id": conversation_id}


# ------------------------------------------------------------------------------
# Saved Questions Endpoints
# ------------------------------------------------------------------------------

@saved_router.post("", response_model=SavedQuestionResponse, status_code=status.HTTP_201_CREATED)
def save_question(
    body: SaveQuestionRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedQuestionResponse:
    """Pin a natural language question for quick re-execution."""
    q_clean = body.question.strip()
    if not q_clean:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "EMPTY_QUESTION",
                "message": "Question text cannot be blank.",
                "hint": "Provide a valid question string to save.",
            },
        )

    saved = SavedQuestion(
        user_id=current_user.id,
        question=q_clean,
        label=body.label.strip() if body.label else None,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return SavedQuestionResponse.model_validate(saved)


@saved_router.get("", response_model=list[SavedQuestionResponse])
def list_saved_questions(
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SavedQuestionResponse]:
    """List pinned questions for the authenticated user (or all if admin)."""
    query = db.query(SavedQuestion)
    if current_user.role != "admin":
        query = query.filter(SavedQuestion.user_id == current_user.id)

    saved_items = query.order_by(SavedQuestion.created_at.desc()).all()
    return [SavedQuestionResponse.model_validate(item) for item in saved_items]


@saved_router.delete("/{saved_id}")
def delete_saved_question(
    saved_id: int,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete a pinned question enforcing user isolation."""
    saved = db.query(SavedQuestion).filter(SavedQuestion.id == saved_id).first()
    if not saved:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "SAVED_QUESTION_NOT_FOUND",
                "message": f"Saved question with ID {saved_id} does not exist.",
                "hint": "Check the saved question ID and try again.",
            },
        )

    if current_user.role != "admin" and saved.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to delete this saved question.",
                "hint": "You can only delete your own saved questions.",
            },
        )

    db.delete(saved)
    db.commit()
    return {"status": "deleted", "id": saved_id}


@saved_router.patch("/{saved_id}", response_model=SavedQuestionResponse)
def update_saved_question(
    saved_id: int,
    body: UpdateSavedQuestionRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedQuestionResponse:
    """Update or rename a pinned question."""
    saved = db.query(SavedQuestion).filter(SavedQuestion.id == saved_id).first()
    if not saved:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "SAVED_QUESTION_NOT_FOUND",
                "message": f"Saved question with ID {saved_id} does not exist.",
                "hint": "Check the saved question ID and try again.",
            },
        )

    if current_user.role != "admin" and saved.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to modify this saved question.",
                "hint": "You can only edit your own saved questions.",
            },
        )

    if body.label is not None:
        saved.label = body.label.strip() if body.label.strip() else None
    if body.question is not None and body.question.strip():
        saved.question = body.question.strip()

    db.commit()
    db.refresh(saved)
    return SavedQuestionResponse.model_validate(saved)


@saved_router.post("/{saved_id}/run")
async def run_saved_question(
    saved_id: int,
    request: Request,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Execute a pinned question and stream live events over SSE while archiving run summary."""
    saved = db.query(SavedQuestion).filter(SavedQuestion.id == saved_id).first()
    if not saved:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "SAVED_QUESTION_NOT_FOUND",
                "message": f"Saved question with ID {saved_id} does not exist.",
                "hint": "Ensure the saved question exists before attempting to run it.",
            },
        )

    # WHY: Enforce user isolation so User B cannot execute User A's private pinned queries
    if current_user.role != "admin" and saved.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to run this saved question.",
                "hint": "You can only re-run questions saved by your account.",
            },
        )

    # Enforce rate limit (20 questions / minute)
    user_key = f"user_{current_user.id}"
    if question_rate_limiter.is_rate_limited(user_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "RATE_LIMIT_EXCEEDED",
                "message": "Rate limit exceeded (maximum 20 questions per minute).",
                "hint": "Please wait a moment before re-running more questions.",
            },
        )
    question_rate_limiter.record_question(user_key)

    provider = get_llm_provider()

    # Pre-create conversation container for this run
    conv = Conversation(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=saved.label or saved.question[:50],
    )
    db.add(conv)
    db.commit()
    conv_id = conv.id

    def saved_run_generator() -> Generator[AgentEvent, None, None]:
        run = AgentRun(
            question=saved.question,
            provider=provider,
            user=current_user.role,
        )

        captured_sql: Optional[str] = None
        captured_summary: Optional[dict[str, Any]] = None
        captured_chart: Optional[dict[str, Any]] = None
        captured_explanation: Optional[str] = None
        run_status: str = "DONE"

        for event in run.run():
            if event.type == "sql":
                captured_sql = event.payload.get("sql")
            elif event.type == "rows":
                # WHY: Truncate stored rows to at most 50 to meet Prompt 21 Step 3
                cols = event.payload.get("columns", [])
                rows = event.payload.get("rows", [])
                count = event.payload.get("row_count", len(rows))
                dur = event.payload.get("duration_ms", 0.0)
                captured_summary = summarize_execution_rows(
                    columns=cols,
                    rows=rows,
                    row_count=count,
                    truncated=event.payload.get("truncated", False),
                    duration_ms=dur,
                )
            elif event.type == "chart":
                captured_chart = event.payload
            elif event.type == "explanation":
                captured_explanation = event.payload.get("explanation")
            elif event.type == "error":
                run_status = "FAILED"
            elif event.type == "done":
                run_status = event.payload.get("status", "DONE")

            yield event

        # Archive execution run to database
        try:
            from app.db.session import SessionLocal
            save_session = SessionLocal()
            if captured_summary is not None and getattr(run, "trace_id", None):
                captured_summary["trace_id"] = run.trace_id
            msg = Message(
                conversation_id=conv_id,
                role="assistant",
                content=captured_explanation,
                sql=captured_sql,
                result_summary=captured_summary,
                chart_spec=captured_chart,
                status=run_status,
                tokens=run.counters.tokens,
                latency_ms=run.counters.total_ms,
                trace_id=getattr(run, "trace_id", None),
            )
            save_session.add(msg)
            save_session.commit()
            save_session.close()
        except Exception:
            pass

    return StreamingResponse(
        _stream_agent_generator(saved_run_generator, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
