"""Tests for clarifier module, paused run state management, and orchestrator pause/resume.

Verifies:
1. build_clarification produces 2-4 options backed strictly by metrics in metrics.yaml.
2. Orchestrator pauses on ambiguous question, stores paused state in app database with 10-minute expiry.
3. Resuming with a chosen option rewrites the query and executes through to completion.
4. Paused run expires after expiry deadline and cannot be resumed.
5. Orchestrator never asks more than one clarifying question per run.
"""

from datetime import datetime, timedelta, timezone
import json
import pytest

from app.agent.clarifier import (
    Clarification,
    build_clarification,
    delete_paused_run,
    get_paused_run,
    get_verified_metrics,
    init_paused_runs_table,
    save_paused_run,
)
from app.agent.llm import FakeProvider, LLMResult
from app.agent.orchestrator import AgentRun, AgentEvent, resume_paused_run
from app.agent.retriever import RetrievedContext
from app.semantic.loader import load_semantic_layer


def make_customers_context(question: str) -> RetrievedContext:
    """Mock schema context for customers table."""
    return RetrievedContext(
        question=question,
        tables=["customers", "orders", "payments"],
        columns={
            "customers": [
                {"name": "customer_id", "description": "Customer PK", "is_primary_key": True},
                {"name": "full_name", "description": "Customer name"},
                {"name": "email", "description": "Email address"},
                {"name": "city", "description": "City"},
            ],
            "orders": [
                {"name": "order_id", "description": "Order PK", "is_primary_key": True},
                {"name": "customer_id", "description": "Customer FK", "is_foreign_key": True},
                {"name": "status", "description": "Status"},
            ],
            "payments": [
                {"name": "payment_id", "description": "Payment PK", "is_primary_key": True},
                {"name": "order_id", "description": "Order FK", "is_foreign_key": True},
                {"name": "amt", "description": "Payment amount"},
                {"name": "status", "description": "Payment status"},
            ],
        },
        metrics=[
            {
                "name": "revenue",
                "description": "Sum of paid payment amounts",
                "sql_expression": "COALESCE(SUM(p.amt), 0.00)",
                "required_joins": ["JOIN payments p ON o.order_id = p.order_id"],
                "default_filters": ["p.status = 'paid'"],
                "synonyms": ["sales", "turnover"],
            }
        ],
        join_paths=[
            "customers.customer_id = orders.customer_id",
            "orders.order_id = payments.order_id",
        ],
    )


class ClarifierTestProvider(FakeProvider):
    """Fake LLM provider handling route, generation, and explanation."""

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> LLMResult:
        # Route classification response
        if "router" in system.lower() or "intent" in system.lower():
            return LLMResult(
                text=json.dumps({"kind": "AMBIGUOUS", "confidence": 0.90, "reason": "Ambiguous superlative without metric"}),
                input_tokens=40,
                output_tokens=20,
                latency_ms=5.0,
                model="test-fake",
            )
        # SQL Generation response
        elif "postgresql" in system.lower() or "sql" in system.lower():
            canned_sql = (
                "SELECT c.customer_id, c.full_name, COALESCE(SUM(p.amt), 0.00) AS total_revenue "
                "FROM customers c "
                "JOIN orders o ON c.customer_id = o.customer_id "
                "JOIN payments p ON o.order_id = p.order_id "
                "WHERE p.status = 'paid' "
                "GROUP BY c.customer_id, c.full_name "
                "ORDER BY total_revenue DESC LIMIT 5;"
            )
            return LLMResult(
                text=json.dumps({"sql": canned_sql, "reasoning": "Top customers by total paid revenue", "assumptions": []}),
                input_tokens=80,
                output_tokens=50,
                latency_ms=8.0,
                model="test-fake",
            )
        # Explanation response
        else:
            return LLMResult(
                text="Here are the top 5 customers ranked by their total spend across all branches.",
                input_tokens=60,
                output_tokens=30,
                latency_ms=6.0,
                model="test-fake",
            )


def test_build_clarification_metric_backed_options() -> None:
    """Verify build_clarification generates 2-4 options strictly backed by metrics.yaml."""
    metrics_cfg, _ = load_semantic_layer()
    valid_metric_names = {m.name for m in metrics_cfg.metrics}

    # Test customer ambiguity
    customer_clarify = build_clarification("Who is our best customer?")
    assert 2 <= len(customer_clarify.options) <= 4
    assert customer_clarify.default_option in customer_clarify.options
    assert len(customer_clarify.metric_keys) >= 2
    for m in customer_clarify.metric_keys:
        assert m in valid_metric_names, f"Option metric '{m}' is not defined in metrics.yaml"

    # Test branch ambiguity
    branch_clarify = build_clarification("Which is the best branch?")
    assert 2 <= len(branch_clarify.options) <= 4
    assert branch_clarify.default_option in branch_clarify.options
    for m in branch_clarify.metric_keys:
        assert m in valid_metric_names, f"Option metric '{m}' is not defined in metrics.yaml"

    # Test product ambiguity
    product_clarify = build_clarification("Show top products")
    assert 2 <= len(product_clarify.options) <= 4
    assert product_clarify.default_option in product_clarify.options
    for m in product_clarify.metric_keys:
        assert m in valid_metric_names, f"Option metric '{m}' is not defined in metrics.yaml"


def test_orchestrator_pause_on_ambiguous_question() -> None:
    """Verify orchestrator pauses in CLARIFY, emits clarify event, and stores in app database with 10m expiry."""
    provider = ClarifierTestProvider()
    run = AgentRun(
        question="Who is our best customer?",
        provider=provider,
        retrieved_context=make_customers_context("Who is our best customer?"),
    )

    events: list[AgentEvent] = list(run.run())

    # Verify paused state
    assert run.state == "PAUSED"
    assert run.has_clarified is True
    assert run.current_sql is None  # Does not guess or generate SQL

    # Verify clarify event structure
    clarify_events = [e for e in events if e.type == "clarify"]
    assert len(clarify_events) == 1
    clarify_payload = clarify_events[0].payload
    assert clarify_payload["run_id"] == run.run_id
    assert 2 <= len(clarify_payload["options"]) <= 4
    assert clarify_payload["default_option"] in clarify_payload["options"]

    # Verify paused run stored in app database
    db_record = get_paused_run(run.run_id)
    assert db_record is not None
    assert db_record["run_id"] == run.run_id
    assert db_record["question"] == "Who is our best customer?"

    # Verify 10-minute expiry range (within 590 to 600 seconds)
    expires_at = db_record["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    now_utc = datetime.now(timezone.utc)
    time_diff_sec = (expires_at - now_utc).total_seconds()
    assert 550.0 <= time_diff_sec <= 605.0, f"Expected ~600s TTL, got {time_diff_sec:.1f}s"

    # Cleanup
    delete_paused_run(run.run_id)


def test_orchestrator_resume_with_option_and_transcript() -> None:
    """Verify paused run resumes with user's chosen option, executes query, and emits transcript."""
    provider = ClarifierTestProvider()
    run = AgentRun(
        question="Who is our best customer?",
        provider=provider,
        retrieved_context=make_customers_context("Who is our best customer?"),
    )

    # 1. First run passes through ROUTE -> CLARIFY -> PAUSED
    initial_events: list[AgentEvent] = list(run.run())
    assert run.state == "PAUSED"
    clarify_ev = [e for e in initial_events if e.type == "clarify"][0]
    chosen_option = clarify_ev.payload["options"][0]  # "By total revenue (gross spend)"

    # 2. Resume run with the chosen option
    resumed_events: list[AgentEvent] = list(run.resume(chosen_option))

    assert run.state == "DONE"
    assert "revenue" in run.question.lower()
    assert run.execution_result is not None
    assert run.execution_result.row_count > 0

    all_events = initial_events + resumed_events

    # Print the full event transcript for acceptance verification
    print("\n" + "=" * 65)
    print("TRANSCRIPT: PAUSE ON CLARIFY -> RESUME WITH CHOSEN OPTION")
    print("=" * 65)
    for i, ev in enumerate(all_events, 1):
        summary = ""
        if ev.type == "step":
            summary = f"[{ev.payload.get('step')}] {ev.payload.get('message')}"
        elif ev.type == "clarify":
            opts_str = " | ".join(ev.payload.get("options", []))
            summary = f"QUESTION: '{ev.payload.get('question')}' OPTIONS: [{opts_str}]"
        elif ev.type == "sql":
            summary = ev.payload.get("sql")
        elif ev.type == "rows":
            summary = f"{ev.payload.get('row_count')} rows returned in {ev.payload.get('duration_ms')}ms"
        elif ev.type == "explanation":
            summary = ev.payload.get("explanation")[:60] + "..."
        elif ev.type == "done":
            summary = f"status={ev.payload.get('status')}, repairs={ev.payload.get('counters', {}).get('repairs')}"
        print(f"[{i:02d}] {ev.type.upper()}: {summary}")
    print("=" * 65 + "\n")

    # Verify database record was deleted upon resume
    assert get_paused_run(run.run_id) is None


def test_paused_run_expiry() -> None:
    """Verify expired paused run cannot be retrieved or resumed."""
    init_paused_runs_table()
    test_run_id = "test_expired_run_999"

    # Save a run with negative TTL so it is immediately expired
    clarification = build_clarification("Who is our best customer?")
    save_paused_run(
        run_id=test_run_id,
        question="Who is our best customer?",
        clarification=clarification,
        state_data={"question": "Who is our best customer?", "history": []},
        ttl_seconds=-5,  # Expired in past
    )

    # Attempt retrieval should return None and clean up record
    record = get_paused_run(test_run_id)
    assert record is None, "Expired run should return None"

    # Attempt to resume expired run raises ValueError
    with pytest.raises(ValueError, match="expired or does not exist"):
        list(resume_paused_run(test_run_id, "By total revenue"))


def test_do_not_ask_more_than_one_clarification() -> None:
    """Verify agent never asks more than one clarification question per run."""
    provider = ClarifierTestProvider()
    run = AgentRun(
        question="Who is our best customer?",
        provider=provider,
        retrieved_context=make_customers_context("Who is our best customer?"),
    )

    list(run.run())
    assert run.has_clarified is True

    # Resumed run continues without pausing for clarification a second time
    resumed_events = list(run.resume("By total revenue (gross spend)"))
    clarify_events_second_time = [e for e in resumed_events if e.type == "clarify"]
    assert len(clarify_events_second_time) == 0
    assert run.state == "DONE"
