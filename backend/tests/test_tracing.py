"""Tests for end-to-end Langfuse tracing, span instrumentation, pricing, and redaction."""

import json
import os
from typing import Any
import pytest
from unittest.mock import MagicMock, patch

from app.agent.orchestrator import AgentRun, AgentEvent
from app.db.models import Message
from app.observability.pricing import PRICE_TABLE, calculate_run_cost, get_model_rates
from app.observability.tracing import (
    CUSTOMER_PERSONAL_FIELDS,
    AgentTrace,
    LangfuseTracer,
    NoOpSpan,
    get_tracer,
    is_personal_field,
    redact_payload,
    redact_rows_table,
    redact_string,
    sanitize_role_tag,
    start_trace,
)


class MockLLM:
    """Deterministic LLM mock returning structured responses."""

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.idx = 0
        self.model = "llama-3.3-70b-versatile"

    def complete(self, system: str, user: str, temperature: float = 0.0, max_tokens: int = 1024):
        from app.agent.llm import LLMResult
        if self.idx < len(self.responses):
            resp = self.responses[self.idx]
            self.idx += 1
        else:
            resp = self.responses[-1] if self.responses else "OK"
        return LLMResult(
            text=resp,
            input_tokens=120,
            output_tokens=45,
            latency_ms=25.0,
            model=self.model,
        )


# ==============================================================================
# 1. PRICING & COST COMPUTATION TESTS
# ==============================================================================

def test_pricing_table_and_rates() -> None:
    """Verify price table has standard model rates with correct positive floats."""
    assert "llama-3.3-70b-versatile" in PRICE_TABLE
    assert "llama-3.1-8b-instant" in PRICE_TABLE
    assert "gpt-4o" in PRICE_TABLE

    rates_70b = get_model_rates("llama-3.3-70b-versatile")
    assert rates_70b["input_per_million"] == 0.59
    assert rates_70b["output_per_million"] == 0.79

    rates_8b = get_model_rates("llama-3.1-8b-instant")
    assert rates_8b["input_per_million"] == 0.05
    assert rates_8b["output_per_million"] == 0.08


def test_pricing_cost_calculation() -> None:
    """Prove cost calculation computes mathematically sound dollar figures."""
    # 1,000,000 input tokens + 1,000,000 output tokens on Llama 3.3 70b
    # Cost should be 0.59 + 0.79 = 1.38 USD
    cost = calculate_run_cost("llama-3.3-70b-versatile", 1_000_000, 1_000_000)
    assert cost == 1.38

    # 10,000 input tokens + 2,000 output tokens on Llama 3.3 70b
    # (10000 / 1e6 * 0.59) + (2000 / 1e6 * 0.79) = 0.0059 + 0.00158 = 0.00748
    cost_small = calculate_run_cost("llama-3.3-70b-versatile", 10_000, 2_000)
    assert abs(cost_small - 0.00748) < 1e-5

    # Unknown model falls back to default rates gracefully
    fallback_cost = calculate_run_cost("custom-finetuned-model", 1_000_000, 1_000_000)
    assert fallback_cost == 1.38


# ==============================================================================
# 2. PII / CUSTOMER PERSONAL FIELD REDACTION TESTS
# ==============================================================================

def test_is_personal_field() -> None:
    """Verify customer personal field detection."""
    assert is_personal_field("email") is True
    assert is_personal_field("customer_email") is True
    assert is_personal_field("phone") is True
    assert is_personal_field("full_name") is True
    assert is_personal_field("password") is True
    assert is_personal_field("order_id") is False
    assert is_personal_field("total_sales") is False
    assert is_personal_field("branch_id") is False


def test_redact_rows_table() -> None:
    """Prove customer personal fields in tabular rows are masked to [REDACTED]."""
    columns = ["customer_id", "full_name", "email", "phone", "city"]
    rows = [
        [101, "Priya Sharma", "priya@example.com", "+91-9876543210", "Hyderabad"],
        [102, "Rahul Varma", "rahul@example.com", "+91-9123456789", "Chennai"],
    ]

    redacted = redact_rows_table(columns, rows)

    assert redacted[0][0] == 101
    assert redacted[0][1] == "[REDACTED]"
    assert redacted[0][2] == "[REDACTED]"
    assert redacted[0][3] == "[REDACTED]"
    assert redacted[0][4] == "Hyderabad"

    assert redacted[1][1] == "[REDACTED]"
    assert redacted[1][2] == "[REDACTED]"
    assert redacted[1][3] == "[REDACTED]"
    assert redacted[1][4] == "Chennai"


def test_redact_payload_nested_and_strings() -> None:
    """Prove arbitrary dictionary payloads and raw strings are sanitized."""
    payload = {
        "user_query": "Contact me at alice@charminar.local or bob@corp.org",
        "customer": {
            "email": "secret@test.com",
            "phone": "555-0199",
            "region": "South",
        },
        "non_pii": "All branches operational",
    }

    clean = redact_payload(payload)
    assert "[REDACTED_EMAIL]" in clean["user_query"]
    assert "alice@charminar.local" not in clean["user_query"]
    assert clean["customer"]["email"] == "[REDACTED]"
    assert clean["customer"]["phone"] == "[REDACTED]"
    assert clean["customer"]["region"] == "South"


# ==============================================================================
# 3. ROLE TAG SANITIZATION (NEVER EMAIL) TESTS
# ==============================================================================

def test_sanitize_role_tag_never_email() -> None:
    """Prove user role is tagged and user email is strictly NEVER used as a tag."""
    # Standard roles
    assert sanitize_role_tag("admin") == "admin"
    assert sanitize_role_tag("analyst") == "analyst"
    assert sanitize_role_tag("viewer") == "viewer"
    assert sanitize_role_tag(None) == "viewer"

    # User dictionary or object
    assert sanitize_role_tag({"role": "analyst"}) == "analyst"

    # CRITICAL: If an email is supplied, it MUST NOT be tagged
    assert sanitize_role_tag("ceo@charminar.local") == "viewer"
    assert sanitize_role_tag("admin@querymind.org") == "viewer"
    assert "@" not in sanitize_role_tag("user@company.com")


# ==============================================================================
# 4. NO-OP TRACING WHEN KEYS MISSING TESTS
# ==============================================================================

def test_tracing_noop_when_keys_missing() -> None:
    """Prove tracing becomes a transparent no-op and app works when keys are removed."""
    # Simulate missing keys
    with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": ""}, clear=True):
        LangfuseTracer.reset()
        tracer = LangfuseTracer()
        assert tracer.is_enabled is False

        trace = tracer.start_trace(run_id="run_123", question="What are branch sales?", user="analyst")
        assert trace.is_noop is True
        assert trace.role == "analyst"
        assert trace.trace_id is not None

        span = trace.start_span("route", input={"question": "What are branch sales?"})
        assert isinstance(span, NoOpSpan)
        span.update(output={"route": "sql_db"})
        span.end(output={"route": "sql_db"})

        cost = trace.finish_run(
            status="DONE",
            tokens=1000,
            input_tokens=800,
            output_tokens=200,
            model="llama-3.3-70b-versatile",
            latency_ms=150.0,
            repair_count=0,
        )
        assert cost > 0.0


def test_agent_run_works_without_langfuse_keys() -> None:
    """Verify AgentRun completes full pipeline cleanly with Langfuse keys removed."""
    from app.agent.retriever import RetrievedContext
    from app.db.executor import ExecutionResult

    with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": ""}, clear=True):
        LangfuseTracer.reset()

        provider = MockLLM([
            json.dumps({"intent": "SQL_QUERY"}),
            json.dumps({"sql": "SELECT branch_id FROM branches LIMIT 1;", "reasoning": "Test", "assumptions": []}),
            "Test explanation",
        ])

        mock_ctx = RetrievedContext(
            question="What is current status?",
            tables=["branches"],
            columns={"branches": [{"name": "branch_id", "description": "Branch ID"}]},
            metrics=[],
            join_paths=[],
        )

        mock_exec = ExecutionResult(
            columns=[{"name": "branch_id", "type": "int4"}],
            rows=[[1]],
            row_count=1,
            truncated=False,
            duration_ms=1.5,
        )

        with patch("app.agent.orchestrator.execute_sql", return_value=mock_exec):
            run = AgentRun(
                question="What is current status?",
                provider=provider,
                retrieved_context=mock_ctx,
                user="analyst",
            )

            events = list(run.run())
            assert len(events) > 0
            assert hasattr(run, "trace_id")
            assert run.trace_id is not None
            assert run.trace.role == "analyst"
            assert run.state == "DONE"


# ==============================================================================
# 5. SPAN INSTRUMENTATION ACROSS ALL STATES
# ==============================================================================

def test_spans_recorded_for_pipeline_states() -> None:
    """Verify spans are recorded for states: route, retrieve, generate, validate, execute, explain."""
    # Create mock raw observations to inspect span calls
    mock_spans: dict[str, MagicMock] = {}
    mock_root = MagicMock()

    def mock_start_observation(name: str, **kwargs: Any) -> MagicMock:
        span_mock = MagicMock()
        mock_spans[name] = span_mock
        return span_mock

    mock_root.start_observation.side_effect = mock_start_observation

    trace = AgentTrace(
        trace_id="trace_test_123",
        run_id="run_test_123",
        question="Show top branches",
        role="analyst",
        raw_root=mock_root,
        client=MagicMock(),
        is_noop=False,
    )

    # State spans: route, retrieve, generate, validate, execute, repair, explain
    trace.start_span("route", input={"question": "Show top branches"})
    trace.end_span("route", output={"kind": "SQL_QUERY"})

    trace.start_span("retrieve", input={"tables": ["branches"]})
    trace.end_span("retrieve", output={"tables": ["branches"]})

    trace.start_span("generate", input={"query": "Show top branches"})
    trace.end_span("generate", output={"sql": "SELECT * FROM branches;"})

    trace.start_span("validate", input={"sql": "SELECT * FROM branches;"})
    trace.end_span("validate", output={"ok": True})

    trace.start_span("execute", input={"sql": "SELECT * FROM branches;"})
    trace.end_span("execute", output={"row_count": 5, "columns": ["branch_id", "email"], "rows": [[1, "secret@b.com"]]})

    trace.start_span("repair", input={"failed_sql": "SELECT invalid;"})
    trace.end_span("repair", output={"repaired_sql": "SELECT * FROM branches;"})

    trace.start_span("explain", input={"sql": "SELECT * FROM branches;"})
    trace.end_span("explain", output={"explanation": "5 branches active"})

    cost = trace.finish_run(
        status="DONE",
        tokens=500,
        input_tokens=400,
        output_tokens=100,
        model="llama-3.3-70b-versatile",
        latency_ms=220.0,
        repair_count=1,
    )

    assert "route" in mock_spans
    assert "retrieve" in mock_spans
    assert "generate" in mock_spans
    assert "validate" in mock_spans
    assert "execute" in mock_spans
    assert "repair" in mock_spans
    assert "explain" in mock_spans

    # Verify finish_run updated root with metrics
    assert mock_root.update.called
    update_kwargs = mock_root.update.call_args[1]
    assert update_kwargs["usage_details"]["input"] == 400
    assert update_kwargs["usage_details"]["output"] == 100
    assert update_kwargs["metadata"]["role"] == "analyst"
    assert update_kwargs["metadata"]["repair_count"] == 1
    assert update_kwargs["metadata"]["final_status"] == "DONE"
    assert update_kwargs["metadata"]["tags"] == ["role:analyst"]
    assert cost > 0.0


# ==============================================================================
# 6. TRACE ID ON MESSAGES TABLE ROW
# ==============================================================================

def test_trace_id_persisted_on_message_model() -> None:
    """Verify trace_id can be stored directly on the Message ORM model."""
    msg = Message(
        conversation_id="conv_test_123",
        role="assistant",
        content="Results compiled",
        sql="SELECT 1;",
        status="DONE",
        tokens=150,
        latency_ms=45.0,
        trace_id="trace_018273645abcdef",
    )
    assert msg.trace_id == "trace_018273645abcdef"


# ==============================================================================
# 7. NEVER BLOCK ON TRACING FAILURE
# ==============================================================================

def test_tracing_never_blocks_user_request_on_failure() -> None:
    """Ensure any exception inside Langfuse SDK is suppressed and execution continues."""
    mock_bad_root = MagicMock()
    mock_bad_root.start_observation.side_effect = RuntimeError("Langfuse API Network Timeout")
    mock_bad_root.update.side_effect = RuntimeError("Langfuse Service 503")

    trace = AgentTrace(
        trace_id="trace_err_test",
        run_id="run_err_test",
        question="Resilient query",
        role="viewer",
        raw_root=mock_bad_root,
        client=MagicMock(),
        is_noop=False,
    )

    # Should not raise exception
    span = trace.start_span("route")
    assert isinstance(span, NoOpSpan)
    trace.end_span("route", output={"status": "OK"})

    # finish_run should not raise exception
    cost = trace.finish_run(
        status="DONE",
        tokens=100,
        input_tokens=80,
        output_tokens=20,
        model="llama-3.3-70b-versatile",
        latency_ms=10.0,
        repair_count=0,
    )
    assert cost >= 0.0
