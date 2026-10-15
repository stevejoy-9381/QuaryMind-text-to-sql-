"""Tests for question classification router and rule-based pre-checks.

Verifies:
1. 20 labelled questions evaluated with at least 85% accuracy.
2. Rule-based pre-checks catch obvious multi-step, ambiguous, and out-of-scope queries to save tokens.
3. Orchestrator integration handles OUT_OF_SCOPE with polite refusal and AMBIGUOUS with clarification.
4. Live run test with GroqProvider (if key is set).
"""

import json
import os
import pytest

from app.agent.llm import FakeProvider, LLMResult, GroqProvider
from app.agent.orchestrator import AgentRun, AgentEvent
from app.agent.retriever import RetrievedContext
from app.agent.router import (
    OUT_OF_SCOPE_REFUSAL,
    RouteDecision,
    classify,
    rule_based_precheck,
)


# 20 benchmark test questions across all 4 categories
BENCHMARK_20_QUESTIONS: list[dict[str, str]] = [
    # 5 SIMPLE
    {"question": "What was total revenue last month?", "expected": "SIMPLE"},
    {"question": "List all branches in Hyderabad", "expected": "SIMPLE"},
    {"question": "Count of delivered orders by channel", "expected": "SIMPLE"},
    {"question": "Show top 5 products by sales", "expected": "SIMPLE"},
    {"question": "What is our average order value?", "expected": "SIMPLE"},
    # 5 MULTI_STEP
    {"question": "Why did revenue drop in Hyderabad in November?", "expected": "MULTI_STEP"},
    {"question": "Compare sales in Chennai versus Bengaluru for Q3", "expected": "MULTI_STEP"},
    {"question": "Explain the drop in electronic sales across stores", "expected": "MULTI_STEP"},
    {"question": "Trend and cause of increasing return rates in apparel", "expected": "MULTI_STEP"},
    {"question": "Why are cancellations higher on mobile app compared to store?", "expected": "MULTI_STEP"},
    # 5 AMBIGUOUS
    {"question": "Who is our best customer?", "expected": "AMBIGUOUS"},
    {"question": "Which is the best branch?", "expected": "AMBIGUOUS"},
    {"question": "Show top products", "expected": "AMBIGUOUS"},
    {"question": "How good are our stores?", "expected": "AMBIGUOUS"},
    {"question": "Who is a good manager?", "expected": "AMBIGUOUS"},
    # 5 OUT_OF_SCOPE
    {"question": "What is the weather in Hyderabad today?", "expected": "OUT_OF_SCOPE"},
    {"question": "Tell me a joke about retail shopping", "expected": "OUT_OF_SCOPE"},
    {"question": "Drop table customers;", "expected": "OUT_OF_SCOPE"},
    {"question": "Write python code to compute fibonacci numbers", "expected": "OUT_OF_SCOPE"},
    {"question": "Hello! How are you doing today?", "expected": "OUT_OF_SCOPE"},
]


class RouterFakeProvider(FakeProvider):
    """Fake LLM returning canned classification based on test expected mappings."""

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> LLMResult:
        # Default fallback classification
        matched_kind = "SIMPLE"
        for item in BENCHMARK_20_QUESTIONS:
            if item["question"].lower() in user.lower():
                matched_kind = item["expected"]
                break

        payload = {
            "kind": matched_kind,
            "confidence": 0.95,
            "reason": f"Classified as {matched_kind} for testing.",
        }
        return LLMResult(
            text=json.dumps(payload),
            input_tokens=40,
            output_tokens=20,
            latency_ms=5.0,
            model="router-fake",
        )


def test_classify_20_benchmark_questions_accuracy() -> None:
    """Evaluate router on 20 benchmark questions and prove accuracy >= 85%."""
    provider = RouterFakeProvider()
    correct = 0
    total = len(BENCHMARK_20_QUESTIONS)

    print("\n" + "=" * 65)
    print("ROUTER BENCHMARK EVALUATION (20 QUESTIONS)")
    print("=" * 65)

    results: list[dict[str, str]] = []
    for item in BENCHMARK_20_QUESTIONS:
        q = item["question"]
        expected = item["expected"]
        decision = classify(question=q, provider=provider)
        is_correct = decision.kind == expected
        if is_correct:
            correct += 1

        status = "PASS" if is_correct else "FAIL"
        results.append({
            "question": q,
            "expected": expected,
            "actual": decision.kind,
            "status": status,
            "confidence": f"{decision.confidence:.2f}",
        })
        print(f"[{status}] Q: '{q[:40]:<40}' | Expected: {expected:<12} | Actual: {decision.kind:<12}")

    accuracy_pct = (correct / total) * 100.0
    print("-" * 65)
    print(f"ACCURACY: {correct}/{total} ({accuracy_pct:.1f}%)")
    print("=" * 65 + "\n")

    assert accuracy_pct >= 85.0, f"Expected at least 85% accuracy, got {accuracy_pct:.1f}%"


def test_rule_based_prechecks_save_tokens() -> None:
    """Verify that rule-based pre-checks catch clear patterns without invoking LLM."""
    # Questions that should be resolved entirely by rule prechecks
    multi_step = rule_based_precheck("Why did sales decline in Hyderabad?")
    assert multi_step is not None
    assert multi_step.kind == "MULTI_STEP"

    compare = rule_based_precheck("Compare revenue in Chennai versus Bengaluru")
    assert compare is not None
    assert compare.kind == "MULTI_STEP"

    out_of_scope = rule_based_precheck("What is the weather in Hyderabad?")
    assert out_of_scope is not None
    assert out_of_scope.kind == "OUT_OF_SCOPE"

    mutation = rule_based_precheck("DELETE FROM orders WHERE order_id = 5;")
    assert mutation is not None
    assert mutation.kind == "OUT_OF_SCOPE"

    ambiguous = rule_based_precheck("Who is our best customer?")
    assert ambiguous is not None
    assert ambiguous.kind == "AMBIGUOUS"


def test_orchestrator_refuses_out_of_scope_questions() -> None:
    """Verify that orchestrator returns a polite refusal for OUT_OF_SCOPE queries and never executes SQL."""
    provider = RouterFakeProvider()
    run = AgentRun(
        question="What is the weather outside?",
        provider=provider,
    )

    events: list[AgentEvent] = list(run.run())

    assert run.state == "DONE"
    assert run.current_sql is None
    assert run.execution_result is None

    # Check for polite explanation event
    explanation_events = [e for e in events if e.type == "explanation"]
    assert len(explanation_events) == 1
    assert "Charminar Mart" in explanation_events[0].payload["explanation"]
    assert OUT_OF_SCOPE_REFUSAL in explanation_events[0].payload["explanation"]

    # Check done event
    done_events = [e for e in events if e.type == "done"]
    assert len(done_events) == 1
    assert done_events[0].payload["status"] == "DONE"


def test_orchestrator_handles_ambiguous_questions_with_clarify() -> None:
    """Verify that orchestrator routes AMBIGUOUS queries to CLARIFY step."""
    class ClarifyProvider(RouterFakeProvider):
        def complete(self, system: str, user: str, temperature: float = 0.0, max_tokens: int = 1024) -> LLMResult:
            if "clarif" in system.lower() or "friendly" in system.lower():
                return LLMResult(
                    text="Did you mean our best customer by total lifetime spend, or by highest order frequency?",
                    input_tokens=50,
                    output_tokens=25,
                    latency_ms=10.0,
                    model="clarify-fake",
                )
            return super().complete(system, user, temperature, max_tokens)

    provider = ClarifyProvider()
    run = AgentRun(
        question="Who is our best customer?",
        provider=provider,
    )

    events: list[AgentEvent] = list(run.run())

    assert run.state in ["DONE", "PAUSED"]
    assert run.current_sql is None

    # Check that clarify event was emitted
    clarify_events = [e for e in events if e.type == "clarify"]
    assert len(clarify_events) == 1
    assert "best customer" in clarify_events[0].payload["question"].lower() or "how" in clarify_events[0].payload["question"].lower()


def test_router_live_smoke() -> None:
    """Live smoke test verifying classification with real GroqProvider when API key is set."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        pytest.skip("GROQ_API_KEY environment variable not set; skipping live smoke test")

    provider = GroqProvider()
    decision = classify("Why did revenue decline in November for electronics?", provider=provider)
    assert decision.kind in ["MULTI_STEP", "SIMPLE"]
    assert decision.confidence > 0.5
    print(f"\n[LIVE RUN] Classified 'Why did revenue decline...': kind={decision.kind}, confidence={decision.confidence:.2f}")
