"""Unit and integration tests for AgentRun explicit state machine orchestrator.

Tests:
1. Success on first try (no repairs needed).
2. Success after 1 repair (recovers from database execution error).
3. Failure after 3 repairs (caps retry loop and emits error event).
4. Validator rejection path (blocks unsafe SQL and attempts repair).
"""

import json
from typing import Any
import pytest

from app.agent.llm import FakeProvider, LLMResult
from app.agent.orchestrator import AgentRun, AgentEvent
from app.agent.retriever import RetrievedContext


def make_branches_context(question: str) -> RetrievedContext:
    """Mock retrieved context for branches table."""
    return RetrievedContext(
        question=question,
        tables=["branches"],
        columns={
            "branches": [
                {"name": "branch_id", "description": "Branch ID primary key", "is_primary_key": True},
                {"name": "name", "description": "Branch name"},
                {"name": "city", "description": "City"},
                {"name": "region", "description": "Region"},
                {"name": "opened_on", "description": "Opening date"},
                {"name": "manager_name", "description": "Manager name"},
            ]
        },
        metrics=[],
        join_paths=[],
    )


def make_orders_context(question: str) -> RetrievedContext:
    """Mock retrieved context for orders table."""
    return RetrievedContext(
        question=question,
        tables=["orders"],
        columns={
            "orders": [
                {"name": "order_id", "description": "Order ID primary key", "is_primary_key": True},
                {"name": "customer_id", "description": "Customer ID foreign key", "is_foreign_key": True},
                {"name": "branch_id", "description": "Branch ID foreign key", "is_foreign_key": True},
                {"name": "order_ts", "description": "Order timestamp"},
                {"name": "status", "description": "Order status"},
                {"name": "channel", "description": "Sales channel"},
                {"name": "discount_amt", "description": "Discount amount"},
            ]
        },
        metrics=[],
        join_paths=[],
    )


class SequentialFakeProvider(FakeProvider):
    """Fake LLM provider returning canned responses in sequential order."""

    def __init__(self, responses: list[str]) -> None:
        super().__init__()
        self.responses = list(responses)
        self.call_index = 0

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> LLMResult:
        if self.call_index < len(self.responses):
            text = self.responses[self.call_index]
            self.call_index += 1
        else:
            text = self.responses[-1]

        self.call_history.append({
            "system": system,
            "user": user,
            "temperature": temperature,
            "max_tokens": max_tokens,
        })

        return LLMResult(
            text=text,
            input_tokens=50,
            output_tokens=30,
            latency_ms=10.0,
            model="sequential-fake-model",
        )


def test_orchestrator_success_first_try() -> None:
    """Prove agent transitions smoothly to DONE on first attempt when query is valid."""
    canned_sql_json = json.dumps({
        "sql": "SELECT branch_id, name, city FROM branches ORDER BY branch_id ASC LIMIT 5;",
        "reasoning": "List first 5 branches",
        "assumptions": ["Branches exist"],
    })

    provider = SequentialFakeProvider([
        json.dumps({"intent": "SQL_QUERY"}),  # ROUTE
        canned_sql_json,                      # GENERATE
        "Here are the top 5 branches in Hyderabad and Bengaluru.",  # EXPLAIN
    ])

    run = AgentRun(
        question="List first 5 branches",
        provider=provider,
        retrieved_context=make_branches_context("List first 5 branches"),
    )

    events: list[AgentEvent] = list(run.run())

    assert run.state == "DONE"
    assert run.counters.repairs == 0
    assert run.execution_result is not None
    assert run.execution_result.row_count == 5

    event_types = [e.type for e in events]
    assert "step" in event_types
    assert "sql" in event_types
    assert "rows" in event_types
    assert "explanation" in event_types
    assert "done" in event_types

    done_event = [e for e in events if e.type == "done"][0]
    assert done_event.payload["status"] == "DONE"
    assert done_event.payload["counters"]["repairs"] == 0


def test_orchestrator_success_after_1_repair() -> None:
    """Prove agent repairs failing SQL (unknown column), re-validates, executes, and succeeds."""
    # 1. ROUTE
    route_resp = json.dumps({"intent": "SQL_QUERY"})

    # 2. GENERATE: returns SQL with a non-existent column 'total_amt'
    bad_sql_json = json.dumps({
        "sql": "SELECT order_id, total_amt FROM orders LIMIT 5;",
        "reasoning": "Selecting order ID and total amount",
        "assumptions": [],
    })

    # 3. REPAIR 1: fixes column to 'discount_amt'
    repaired_sql = "```sql\nSELECT order_id, discount_amt FROM orders LIMIT 5;\n```"

    # 4. EXPLAIN
    explain_resp = "Found 5 orders with their promotional discount amounts."

    provider = SequentialFakeProvider([
        route_resp,
        bad_sql_json,
        repaired_sql,
        explain_resp,
    ])

    run = AgentRun(
        question="Show order discounts",
        provider=provider,
        retrieved_context=make_orders_context("Show order discounts"),
    )

    events: list[AgentEvent] = list(run.run())

    assert run.state == "DONE"
    assert run.counters.repairs == 1
    assert run.execution_result is not None
    assert run.execution_result.row_count == 5

    # Print the event sequence for verification and acceptance recording
    print("\n--- EVENT SEQUENCE: SUCCESS AFTER 1 REPAIR ---")
    for i, ev in enumerate(events, 1):
        summary = ""
        if ev.type == "step":
            summary = f"[{ev.payload.get('step')}] {ev.payload.get('message')}"
        elif ev.type == "sql":
            summary = ev.payload.get("sql")
        elif ev.type == "rows":
            summary = f"{ev.payload.get('row_count')} rows returned"
        elif ev.type == "explanation":
            summary = ev.payload.get("explanation")[:60] + "..."
        elif ev.type == "done":
            summary = f"status={ev.payload.get('status')}, repairs={ev.payload.get('counters', {}).get('repairs')}"
        print(f"[{i:02d}] {ev.type.upper()}: {summary}")
    print("----------------------------------------------\n")

    event_types = [e.type for e in events]
    assert event_types.count("sql") >= 2  # initial SQL + repaired SQL
    assert "rows" in event_types
    assert "done" in event_types


def test_orchestrator_failure_after_3_repairs() -> None:
    """Prove agent limits repair attempts to exactly 3 and transitions to FAILED without infinite loop."""
    route_resp = json.dumps({"intent": "SQL_QUERY"})

    # Initial bad SQL
    bad_sql_json = json.dumps({
        "sql": "SELECT ghost_col_0 FROM orders;",
        "reasoning": "Query non-existent column",
        "assumptions": [],
    })

    # 3 consecutive bad repairs
    repair_1 = "```sql\nSELECT ghost_col_1 FROM orders;\n```"
    repair_2 = "```sql\nSELECT ghost_col_2 FROM orders;\n```"
    repair_3 = "```sql\nSELECT ghost_col_3 FROM orders;\n```"

    provider = SequentialFakeProvider([
        route_resp,
        bad_sql_json,
        repair_1,
        repair_2,
        repair_3,
    ])

    run = AgentRun(
        question="Find ghost column",
        provider=provider,
        retrieved_context=make_orders_context("Find ghost column"),
    )

    events: list[AgentEvent] = list(run.run())

    assert run.state == "FAILED"
    assert run.counters.repairs == 3

    event_types = [e.type for e in events]
    assert "error" in event_types
    assert "done" in event_types

    done_event = [e for e in events if e.type == "done"][0]
    assert done_event.payload["status"] == "FAILED"
    assert done_event.payload["counters"]["repairs"] == 3


def test_orchestrator_validator_rejection_path() -> None:
    """Prove agent catches queries rejected by security validator and initiates repair loop."""
    route_resp = json.dumps({"intent": "SQL_QUERY"})

    # Generate query with multiple statements (security violation caught by validator)
    stacked_sql_json = json.dumps({
        "sql": "SELECT * FROM branches; SELECT * FROM orders;",
        "reasoning": "Stacked multiple statements attempt",
        "assumptions": [],
    })

    # Repair with safe, valid query
    safe_sql = "```sql\nSELECT branch_id, name, city FROM branches LIMIT 10;\n```"
    explain_resp = "Retrieved 10 branches safely."

    provider = SequentialFakeProvider([
        route_resp,
        stacked_sql_json,
        safe_sql,
        explain_resp,
    ])

    run = AgentRun(
        question="List branches",
        provider=provider,
        retrieved_context=make_branches_context("List branches"),
    )

    events: list[AgentEvent] = list(run.run())

    assert run.state == "DONE"
    assert run.counters.repairs == 1
    assert run.execution_result is not None

    # Verify that a validation rejection step event was emitted
    validation_steps = [
        e.payload.get("message", "")
        for e in events
        if e.type == "step" and e.payload.get("step") == "VALIDATE"
    ]
    assert any("Multiple statements" in msg or "rejected" in msg for msg in validation_steps)
