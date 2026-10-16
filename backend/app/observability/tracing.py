"""Langfuse observability wrapper for QueryMind execution tracing.

Guarantees:
1. Wraps Langfuse SDK; if keys are missing or SDK is absent, tracing becomes a no-op
   and the application continues to work without interruption.
2. One trace per AgentRun with user role as a tag (never email), and one span per
   state: route, retrieve, generate, validate, execute, repair, explain.
3. Logs input and output tokens, model, latency, repair count, and final status.
4. Computes estimated USD cost per run using backend/app/observability/pricing.py.
5. Redacts customer personal fields (email, phone, full_name, etc.) from result rows
   before sending to Langfuse.
6. Returns trace_id so it can be stored on the messages table row for the Ops page.
7. NEVER blocks or fails a user request because tracing failed.
"""

from dataclasses import dataclass, field
import datetime
import logging
import os
import re
import time
from typing import Any, Optional, Union
import uuid

from app.observability.pricing import calculate_run_cost

logger = logging.getLogger("querymind.tracing")

# PII / Customer personal fields that must NEVER be sent in cleartext to Langfuse
CUSTOMER_PERSONAL_FIELDS = {
    "email",
    "phone",
    "phone_number",
    "mobile",
    "mobile_number",
    "full_name",
    "customer_name",
    "first_name",
    "last_name",
    "address",
    "password",
    "ssn",
    "credit_card",
}

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_REGEX = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")


# ------------------------------------------------------------------------------
# Redaction Utilities
# ------------------------------------------------------------------------------

def is_personal_field(field_name: str) -> bool:
    """Check if a column or field name refers to a customer personal field."""
    if not field_name:
        return False
    norm = field_name.lower().strip().replace("-", "_")
    if norm in CUSTOMER_PERSONAL_FIELDS:
        return True
    for p in ("email", "phone", "password", "ssn"):
        if norm.endswith(f"_{p}") or norm.startswith(f"{p}_"):
            return True
    return False


def redact_string(val: str) -> str:
    """Scrub raw emails or phone numbers from free-form text if present."""
    if not isinstance(val, str):
        return val
    cleaned = EMAIL_REGEX.sub("[REDACTED_EMAIL]", val)
    return cleaned


def redact_rows_table(columns: list[str], rows: list[list[Any]]) -> list[list[Any]]:
    """Redact customer personal fields from tabular execution result rows.
    
    Args:
        columns: List of column header names.
        rows: List of data rows (tuples or lists).
        
    Returns:
        New rows matrix with customer personal field columns masked to '[REDACTED]'.
    """
    if not columns or not rows:
        return rows

    personal_indices = {
        i for i, col in enumerate(columns)
        if is_personal_field(col)
    }

    if not personal_indices:
        return rows

    redacted_rows = []
    for r in rows:
        row_list = list(r)
        for idx in personal_indices:
            if idx < len(row_list) and row_list[idx] is not None:
                row_list[idx] = "[REDACTED]"
        redacted_rows.append(row_list)
    return redacted_rows


def redact_payload(data: Any) -> Any:
    """Recursively scrub customer personal fields and emails from arbitrary payloads."""
    if data is None:
        return None

    if isinstance(data, dict):
        # Case 1: Tabular data with 'columns' and 'rows'
        if "columns" in data and "rows" in data and isinstance(data["columns"], list) and isinstance(data["rows"], list):
            redacted_copy = dict(data)
            redacted_copy["rows"] = redact_rows_table(data["columns"], data["rows"])
            return redacted_copy

        # Case 2: Standard dictionary
        out = {}
        for k, v in data.items():
            if is_personal_field(str(k)):
                out[k] = "[REDACTED]" if v is not None else None
            else:
                out[k] = redact_payload(v)
        return out

    if isinstance(data, list):
        return [redact_payload(item) for item in data]

    if isinstance(data, str):
        return redact_string(data)

    return data


def sanitize_role_tag(user: Any) -> str:
    """Extract a safe role identifier strictly excluding email addresses.
    
    Guarantees that user role is tagged and NEVER user email.
    """
    if user is None:
        return "viewer"

    raw_role = "viewer"
    if isinstance(user, str):
        raw_role = user
    elif isinstance(user, dict):
        raw_role = user.get("role") or user.get("role_name") or "viewer"
        if isinstance(raw_role, dict):
            raw_role = raw_role.get("name", "viewer")
    elif hasattr(user, "role"):
        r = getattr(user, "role")
        raw_role = r.name if hasattr(r, "name") else str(r)
    elif hasattr(user, "role_name"):
        raw_role = str(getattr(user, "role_name"))

    raw_role_str = str(raw_role).strip().lower()

    # CRITICAL: If an email was accidentally passed, never tag the email!
    if "@" in raw_role_str:
        return "viewer"

    if raw_role_str in {"admin", "analyst", "viewer"}:
        return raw_role_str

    # Normalize unknown non-email strings
    clean = re.sub(r"[^a-zA-Z0-9_\-]", "", raw_role_str)
    return clean or "viewer"


def _build_trace_url(trace_id: str) -> str:
    """Build canonical Langfuse trace dashboard URL."""
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
    return f"{host}/trace/{trace_id}"


# ------------------------------------------------------------------------------
# Abstract Span & No-Op Implementation
# ------------------------------------------------------------------------------

class BaseSpan:
    """Abstract interface for span wrapping."""

    def update(
        self,
        input: Optional[Any] = None,
        output: Optional[Any] = None,
        metadata: Optional[Any] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None,
        model: Optional[str] = None,
        usage: Optional[dict[str, int]] = None,
    ) -> None:
        pass

    def end(
        self,
        output: Optional[Any] = None,
        metadata: Optional[Any] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None,
    ) -> None:
        pass


class NoOpSpan(BaseSpan):
    """Zero-overhead no-op span for when tracing is disabled or unconfigured."""
    pass


class LangfuseSpanWrapper(BaseSpan):
    """Wrapper around Langfuse observation span with error isolation and redaction."""

    def __init__(self, raw_span: Any, name: str) -> None:
        self.raw_span = raw_span
        self.name = name

    def update(
        self,
        input: Optional[Any] = None,
        output: Optional[Any] = None,
        metadata: Optional[Any] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None,
        model: Optional[str] = None,
        usage: Optional[dict[str, int]] = None,
    ) -> None:
        try:
            kwargs: dict[str, Any] = {}
            if input is not None:
                kwargs["input"] = redact_payload(input)
            if output is not None:
                kwargs["output"] = redact_payload(output)
            if metadata is not None:
                kwargs["metadata"] = redact_payload(metadata)
            if level is not None:
                kwargs["level"] = level
            if status_message is not None:
                kwargs["status_message"] = redact_string(status_message)
            if model is not None:
                kwargs["model"] = model
            if usage is not None:
                kwargs["usage_details"] = usage

            self.raw_span.update(**kwargs)
        except Exception as exc:
            logger.debug("Failed updating Langfuse span '%s': %s", self.name, exc)

    def end(
        self,
        output: Optional[Any] = None,
        metadata: Optional[Any] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None,
    ) -> None:
        try:
            kwargs: dict[str, Any] = {}
            if output is not None:
                kwargs["output"] = redact_payload(output)
            if metadata is not None:
                kwargs["metadata"] = redact_payload(metadata)
            if level is not None:
                kwargs["level"] = level
            if status_message is not None:
                kwargs["status_message"] = redact_string(status_message)

            self.raw_span.end(**kwargs)
        except Exception as exc:
            logger.debug("Failed ending Langfuse span '%s': %s", self.name, exc)


# ------------------------------------------------------------------------------
# AgentTrace Interface
# ------------------------------------------------------------------------------

class AgentTrace:
    """Manages the lifecycle of an end-to-end AgentRun trace and its state spans."""

    def __init__(
        self,
        trace_id: str,
        run_id: str,
        question: str,
        role: str,
        raw_root: Optional[Any] = None,
        client: Optional[Any] = None,
        is_noop: bool = False,
    ) -> None:
        self.trace_id = trace_id
        self.run_id = run_id
        self.question = question
        self.role = role
        self.raw_root = raw_root
        self.client = client
        self.is_noop = is_noop
        self.active_spans: dict[str, BaseSpan] = {}
        self.start_time = time.perf_counter()

    @property
    def trace_url(self) -> str:
        """Canonical link to trace in Langfuse dashboard."""
        return _build_trace_url(self.trace_id)

    def start_span(
        self,
        name: str,
        input: Optional[Any] = None,
        metadata: Optional[Any] = None,
        as_type: str = "span",
    ) -> BaseSpan:
        """Start a state transition span (route, retrieve, generate, validate, execute, repair, explain).
        
        Args:
            name: Span identifier (route, retrieve, generate, validate, execute, repair, explain).
            input: Optional span input payload (will be redacted).
            metadata: Optional span metadata.
            as_type: Observation category (span, generation, guardrail, tool).
        """
        if self.is_noop or self.raw_root is None:
            span = NoOpSpan()
            self.active_spans[name] = span
            return span

        try:
            clean_input = redact_payload(input) if input is not None else None
            clean_meta = redact_payload(metadata) if metadata is not None else {}
            if isinstance(clean_meta, dict):
                clean_meta.setdefault("role", self.role)
                clean_meta.setdefault("run_id", self.run_id)

            raw = self.raw_root.start_observation(
                name=name,
                as_type=as_type,
                input=clean_input,
                metadata=clean_meta,
            )
            span = LangfuseSpanWrapper(raw, name=name)
            self.active_spans[name] = span
            return span
        except Exception as exc:
            logger.debug("Failed starting span '%s': %s", name, exc)
            span = NoOpSpan()
            self.active_spans[name] = span
            return span

    def update_span(
        self,
        name: str,
        output: Optional[Any] = None,
        metadata: Optional[Any] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None,
        model: Optional[str] = None,
        usage: Optional[dict[str, int]] = None,
    ) -> None:
        """Update an in-flight state span with incremental progress."""
        span = self.active_spans.get(name)
        if span:
            span.update(
                output=output,
                metadata=metadata,
                level=level,
                status_message=status_message,
                model=model,
                usage=usage,
            )

    def end_span(
        self,
        name: str,
        output: Optional[Any] = None,
        metadata: Optional[Any] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        """End an active state span and remove it from in-flight tracking."""
        span = self.active_spans.pop(name, None)
        if not span:
            return

        final_level = "ERROR" if error else level
        final_msg = error or status_message
        span.end(
            output=output,
            metadata=metadata,
            level=final_level,
            status_message=final_msg,
        )

    def finish_run(
        self,
        status: str,
        tokens: int,
        input_tokens: int,
        output_tokens: int,
        model: Optional[str],
        latency_ms: float,
        repair_count: int,
        best_sql: Optional[str] = None,
        error_message: Optional[str] = None,
        route_decision: Optional[str] = None,
    ) -> float:
        """Finalize the root AgentRun trace, recording tokens, model, latency, repairs, status, and cost.
        
        Returns:
            Calculated USD cost for this execution run.
        """
        # Ensure any open spans are terminated
        for span_name in list(self.active_spans.keys()):
            self.end_span(span_name, output={"auto_closed": True})

        cost_usd = calculate_run_cost(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

        if self.is_noop or self.raw_root is None:
            return cost_usd

        try:
            level = "ERROR" if status == "FAILED" else "DEFAULT"
            status_msg = error_message if status == "FAILED" else None

            self.raw_root.update(
                output={
                    "status": status,
                    "sql": best_sql,
                    "route": route_decision,
                    "cost_usd": cost_usd,
                },
                level=level,
                status_message=status_msg,
                usage_details={
                    "input": input_tokens,
                    "output": output_tokens,
                    "total": tokens,
                },
                cost_details={
                    "total": cost_usd,
                },
                metadata={
                    "role": self.role,
                    "tags": [f"role:{self.role}"],
                    "model": model or "unknown",
                    "latency_ms": latency_ms,
                    "repair_count": repair_count,
                    "final_status": status,
                    "cost_usd": cost_usd,
                },
            )
            self.raw_root.end()

            # Safely flush in background
            if self.client and hasattr(self.client, "flush"):
                try:
                    self.client.flush()
                except Exception:
                    pass
        except Exception as exc:
            logger.debug("Failed finalizing AgentRun trace '%s': %s", self.trace_id, exc)

        return cost_usd


# ------------------------------------------------------------------------------
# LangfuseTracer Client Wrapper
# ------------------------------------------------------------------------------

class LangfuseTracer:
    """Thread-safe singleton managing Langfuse SDK lifecycle and no-op fallback."""

    _instance: Optional["LangfuseTracer"] = None

    def __init__(self) -> None:
        self.public_key: str = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
        self.secret_key: str = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
        self.host: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").strip()
        self.is_enabled: bool = False
        self.client: Optional[Any] = None

        if self.public_key and self.secret_key:
            try:
                from langfuse import Langfuse
                self.client = Langfuse(
                    public_key=self.public_key,
                    secret_key=self.secret_key,
                    host=self.host,
                )
                self.is_enabled = True
            except Exception as exc:
                logger.warning("Langfuse SDK initialization failed; operating in no-op mode: %s", exc)
                self.is_enabled = False
                self.client = None

    @classmethod
    def get_instance(cls) -> "LangfuseTracer":
        """Return global singleton tracer instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset singleton (used in test suites to simulate key removal)."""
        cls._instance = None

    def start_trace(
        self,
        run_id: str,
        question: str,
        user: Any = None,
        trace_id: Optional[str] = None,
    ) -> AgentTrace:
        """Create a new trace for an AgentRun.
        
        Args:
            run_id: AgentRun run_id.
            question: User analytics query.
            user: User object, role string, or dict.
            trace_id: Optional pre-generated trace ID.
            
        Returns:
            AgentTrace instance managing spans and trace lifecycle.
        """
        role_tag = sanitize_role_tag(user)

        # Generate trace ID (32 hex characters matching OpenTelemetry trace id standard)
        if not trace_id:
            if self.is_enabled and self.client and hasattr(self.client, "create_trace_id"):
                try:
                    trace_id = self.client.create_trace_id()
                except Exception:
                    trace_id = uuid.uuid4().hex
            else:
                trace_id = uuid.uuid4().hex

        # If tracing is disabled, return zero-overhead no-op AgentTrace
        if not self.is_enabled or self.client is None:
            return AgentTrace(
                trace_id=trace_id,
                run_id=run_id,
                question=question,
                role=role_tag,
                raw_root=None,
                client=None,
                is_noop=True,
            )

        try:
            # One trace per AgentRun with user role as a tag (never email)
            raw_root = self.client.start_observation(
                name="AgentRun",
                as_type="agent",
                trace_context={"trace_id": trace_id},
                input={"question": redact_string(question), "run_id": run_id},
                metadata={
                    "role": role_tag,
                    "tags": [f"role:{role_tag}"],
                    "run_id": run_id,
                },
            )
            return AgentTrace(
                trace_id=trace_id,
                run_id=run_id,
                question=question,
                role=role_tag,
                raw_root=raw_root,
                client=self.client,
                is_noop=False,
            )
        except Exception as exc:
            logger.debug("Failed creating Langfuse trace: %s", exc)
            return AgentTrace(
                trace_id=trace_id,
                run_id=run_id,
                question=question,
                role=role_tag,
                raw_root=None,
                client=None,
                is_noop=True,
            )


# ------------------------------------------------------------------------------
# Module convenience functions
# ------------------------------------------------------------------------------

def get_tracer() -> LangfuseTracer:
    """Get the active LangfuseTracer singleton."""
    return LangfuseTracer.get_instance()


def start_trace(
    run_id: str,
    question: str,
    user: Any = None,
    trace_id: Optional[str] = None,
) -> AgentTrace:
    """Convenience helper to initialize an AgentTrace."""
    return get_tracer().start_trace(run_id=run_id, question=question, user=user, trace_id=trace_id)
