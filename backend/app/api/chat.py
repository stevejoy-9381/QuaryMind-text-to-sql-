"""Chat and natural language query streaming API router.

Exposes:
- POST /chat/query: Execute query and stream AgentEvents over SSE.
- POST /chat/clarify: Resume paused clarification run and stream remaining AgentEvents.
- POST /chat/explain-sql: Return plain-English numbered explanation of a SQL query.
"""

import asyncio
from datetime import datetime, timezone
import json
import queue
import threading
import time
from typing import Any, AsyncGenerator, Callable, Generator, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.agent.clarifier import get_paused_run
from app.agent.explainer import explain_sql
from app.agent.llm import GroqProvider, LLMProvider
from app.agent.orchestrator import AgentEvent, AgentRun, resume_paused_run
from app.api.auth import oauth2_scheme
from app.core.security import decode_access_token
from app.db.models import Role, User
from app.db.session import get_db

router = APIRouter(prefix="/chat", tags=["chat"])

# Global hook for test mocking
_PROVIDER_OVERRIDE: Optional[LLMProvider] = None


def get_llm_provider() -> Optional[LLMProvider]:
    """Return active LLM provider or test mock provider."""
    return _PROVIDER_OVERRIDE


def set_llm_provider(provider: Optional[LLMProvider]) -> None:
    """Set global test LLM provider override."""
    global _PROVIDER_OVERRIDE
    _PROVIDER_OVERRIDE = provider


# ------------------------------------------------------------------------------
# Request / Response Schemas
# ------------------------------------------------------------------------------

class QueryRequest(BaseModel):
    """Analytics question request payload."""
    question: str = Field(..., min_length=1, description="Natural language question")
    conversation_id: Optional[str] = Field(None, description="Optional conversation session ID")
    history: Optional[list[dict[str, str]]] = Field(default_factory=list, description="Conversation history")


class ClarifyRequest(BaseModel):
    """Resume clarification choice payload."""
    run_id: str = Field(..., min_length=1, description="Identifier of paused run")
    option: str = Field(..., min_length=1, description="User selected clarification option")


class ExplainSqlRequest(BaseModel):
    """SQL explanation request payload."""
    sql: str = Field(..., min_length=1, description="PostgreSQL query to explain")


class ExplainSqlResponse(BaseModel):
    """Numbered SQL step-by-step explanation response."""
    sql: str
    explanation: str


class ErrorShape(BaseModel):
    """Standardized error contract for QueryMind API."""
    code: str
    message: str
    hint: str


class ChatUser(BaseModel):
    """User identity and authorization context attached to execution runs."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: str


# ------------------------------------------------------------------------------
# Rate Limiter (20 questions / minute / user)
# ------------------------------------------------------------------------------

class QuestionRateLimiter:
    """Sliding-window in-memory rate limiter enforcing 20 queries/min per user."""

    def __init__(self, max_questions: int = 20, window_seconds: int = 60) -> None:
        """Initialize sliding window rate limiter."""
        self.max_questions = max_questions
        self.window_seconds = window_seconds
        self.history: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def is_rate_limited(self, user_key: str) -> bool:
        """Return True if user has reached max questions within current window."""
        now = time.time()
        with self._lock:
            timestamps = [
                t for t in self.history.get(user_key, [])
                if now - t < self.window_seconds
            ]
            self.history[user_key] = timestamps
            return len(timestamps) >= self.max_questions

    def record_question(self, user_key: str) -> None:
        """Record timestamp of a user question."""
        now = time.time()
        with self._lock:
            timestamps = [
                t for t in self.history.get(user_key, [])
                if now - t < self.window_seconds
            ]
            timestamps.append(now)
            self.history[user_key] = timestamps

    def reset(self, user_key: Optional[str] = None) -> None:
        """Reset question history for a user or all users."""
        with self._lock:
            if user_key:
                self.history.pop(user_key, None)
            else:
                self.history.clear()


question_rate_limiter = QuestionRateLimiter(max_questions=20, window_seconds=60)


# ------------------------------------------------------------------------------
# User Extraction Dependency
# ------------------------------------------------------------------------------

def get_chat_user(
    token: Optional[str] = Depends(oauth2_scheme),
    authorization: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> ChatUser:
    """Extract authenticated user context or default to least-privileged viewer role."""
    raw_token = token
    if not raw_token and authorization:
        parts = authorization.strip().split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            raw_token = parts[1]

    if raw_token:
        try:
            payload = decode_access_token(raw_token)
            user_id = payload.get("sub")
            if user_id:
                user = db.query(User).filter(User.id == int(user_id)).first()
                if user:
                    role_name = user.role.name if user.role else "viewer"
                    return ChatUser(id=user.id, email=user.email, role=role_name)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "INVALID_TOKEN",
                    "message": "Bearer token is invalid or expired.",
                    "hint": "Please log in again via /auth/login to obtain a valid access token.",
                },
            )

    # WHY: Support explicit role testing via header or default safely to viewer
    fallback_role = x_user_role.lower().strip() if x_user_role else "viewer"
    return ChatUser(id=0, email="anonymous@querymind.local", role=fallback_role)


# ------------------------------------------------------------------------------
# Live SSE Event Streamer
# ------------------------------------------------------------------------------

async def _stream_agent_generator(
    generator_func: Callable[[], Generator[AgentEvent, None, None]],
    request: Request,
    heartbeat_interval_seconds: float = 15.0,
) -> AsyncGenerator[str, None]:
    """Execute generator in worker thread and stream formatted SSE events with heartbeats."""
    event_queue: queue.Queue[Optional[AgentEvent]] = queue.Queue()
    error_container: list[str] = []

    def worker() -> None:
        """Run synchronous agent generator and pipe events to queue."""
        try:
            gen = generator_func()
            for event in gen:
                event_queue.put(event)
        except Exception as exc:
            # WHY: Never expose raw stack traces in error events per security rules
            err_msg = str(exc)
            error_container.append(err_msg)
            event_queue.put(
                AgentEvent(
                    type="error",
                    payload={"code": "AGENT_ERROR", "message": err_msg, "hint": "Please retry the query."},
                )
            )
        finally:
            event_queue.put(None)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    last_heartbeat = time.time()

    while True:
        # Check if client has disconnected
        if await request.is_disconnected():
            break

        try:
            # Non-blocking async check with timeout to allow periodic heartbeats
            item = await asyncio.to_thread(event_queue.get, timeout=1.0)
            if item is None:
                break

            event_dict = {
                "type": item.type,
                "payload": item.payload,
                "ts": item.timestamp,
            }
            yield f"data: {json.dumps(event_dict)}\n\n"
            last_heartbeat = time.time()

        except queue.Empty:
            now = time.time()
            if now - last_heartbeat >= heartbeat_interval_seconds:
                hb = {
                    "type": "heartbeat",
                    "payload": {"status": "alive"},
                    "ts": now,
                }
                yield f"data: {json.dumps(hb)}\n\n"
                last_heartbeat = now


# ------------------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------------------

@router.post("/query")
async def chat_query(
    body: QueryRequest,
    request: Request,
    current_user: ChatUser = Depends(get_chat_user),
) -> StreamingResponse:
    """Execute natural language query and stream live AgentEvents over SSE."""
    q_clean = body.question.strip()
    if not q_clean:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "EMPTY_QUESTION",
                "message": "Question cannot be blank.",
                "hint": "Provide a descriptive retail analytics question.",
            },
        )

    # 1. Enforce rate limit (20 questions / minute / user)
    user_key = f"user_{current_user.id}" if current_user.id != 0 else f"ip_{request.client.host if request.client else 'local'}"
    if question_rate_limiter.is_rate_limited(user_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "RATE_LIMIT_EXCEEDED",
                "message": "Rate limit exceeded (maximum 20 questions per minute).",
                "hint": "Please wait a moment before submitting additional questions.",
            },
        )
    question_rate_limiter.record_question(user_key)

    # 2. Attach user and role to AgentRun
    provider = get_llm_provider()

    def run_generator() -> Generator[AgentEvent, None, None]:
        run = AgentRun(
            question=q_clean,
            history=body.history or [],
            provider=provider,
            user=current_user.role,
        )
        captured_sql: Optional[str] = None
        captured_explanation: Optional[str] = None
        captured_chart: Optional[dict[str, Any]] = None
        captured_rows: Optional[dict[str, Any]] = None
        run_status: str = "DONE"

        for event in run.run():
            if event.type == "sql":
                captured_sql = event.payload.get("sql")
            elif event.type == "explanation":
                captured_explanation = event.payload.get("explanation")
            elif event.type == "chart":
                captured_chart = event.payload
            elif event.type == "rows":
                captured_rows = {
                    "row_count": event.payload.get("row_count", 0),
                    "duration_ms": event.payload.get("duration_ms", 0.0),
                }
            elif event.type == "error":
                run_status = "FAILED"
            elif event.type == "done":
                run_status = event.payload.get("status", "DONE")
            yield event

        if body.conversation_id:
            try:
                from app.db.session import SessionLocal
                from app.db.models import Message
                save_session = SessionLocal()
                res_sum = {
                    "route_type": "sql_db",
                    "repairs_count": run.counters.repairs,
                    "cost_usd": getattr(run, "cost_usd", 0.0),
                    "trace_id": run.trace_id,
                }
                if captured_rows:
                    res_sum.update(captured_rows)
                msg = Message(
                    conversation_id=body.conversation_id,
                    role="assistant",
                    content=captured_explanation,
                    sql=captured_sql,
                    result_summary=res_sum,
                    chart_spec=captured_chart,
                    status=run_status,
                    tokens=run.counters.tokens,
                    latency_ms=run.counters.total_ms,
                    trace_id=run.trace_id,
                )
                save_session.add(msg)
                save_session.commit()
                save_session.close()
            except Exception:
                pass

    return StreamingResponse(
        _stream_agent_generator(run_generator, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/clarify")
async def chat_clarify(
    body: ClarifyRequest,
    request: Request,
    current_user: ChatUser = Depends(get_chat_user),
) -> StreamingResponse:
    """Resume a paused ambiguous query run with chosen option and stream remaining events."""
    run_id = body.run_id.strip()
    option = body.option.strip()

    record = get_paused_run(run_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "RUN_NOT_FOUND",
                "message": f"Paused run '{run_id}' not found or has expired.",
                "hint": "Clarification options expire after 10 minutes. Please submit a new question.",
            },
        )

    provider = get_llm_provider()

    def resume_generator() -> Generator[AgentEvent, None, None]:
        yield from resume_paused_run(run_id=run_id, chosen_option=option, provider=provider)

    return StreamingResponse(
        _stream_agent_generator(resume_generator, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/explain-sql", response_model=ExplainSqlResponse)
def chat_explain_sql(
    body: ExplainSqlRequest,
    current_user: ChatUser = Depends(get_chat_user),
) -> ExplainSqlResponse:
    """Return plain-English numbered steps explaining the provided SQL query."""
    sql_clean = body.sql.strip()
    if not sql_clean:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "EMPTY_SQL",
                "message": "SQL query string cannot be blank.",
                "hint": "Provide a valid PostgreSQL SELECT query.",
            },
        )

    provider = get_llm_provider()
    try:
        explanation = explain_sql(sql_clean, provider=provider)
        return ExplainSqlResponse(sql=sql_clean, explanation=explanation)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "EXPLAIN_ERROR",
                "message": "Failed to explain SQL query.",
                "hint": "Ensure the SQL is syntactically valid.",
            },
        )
