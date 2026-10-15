"""Unit and integration tests for the SQL generator agent.

Verifies strict JSON schema parsing, SELECT/WITH constraints, few-shot seed loading,
and includes a live smoke test marked with @pytest.mark.live (skipped by default).
"""

import json
import os
import pytest

from app.agent.generator import (
    GeneratedSQL,
    GenerationFormatError,
    format_few_shot_examples,
    generate_sql,
    load_seed_examples,
    parse_generated_json,
)
from app.agent.llm import FakeProvider
from app.agent.retriever import RetrievedContext


def test_parse_generated_json_valid() -> None:
    """Prove parse_generated_json correctly unpacks compliant JSON objects."""
    raw = json.dumps({
        "sql": "SELECT branch_id, city FROM branches WHERE city = 'Hyderabad';",
        "reasoning": "Retrieve Hyderabad branches for location reporting",
        "assumptions": ["Branches table contains all active outlets"],
    })

    result = parse_generated_json(raw)
    assert isinstance(result, GeneratedSQL)
    assert result.sql.startswith("SELECT")
    assert result.reasoning == "Retrieve Hyderabad branches for location reporting"
    assert result.assumptions == ["Branches table contains all active outlets"]


def test_parse_generated_json_with_markdown_fences() -> None:
    """Prove parse_generated_json strips markdown code fences if model adds them."""
    raw = (
        "```json\n"
        "{\n"
        '  "sql": "WITH deliv AS (SELECT order_id FROM orders WHERE status = \'delivered\') SELECT COUNT(*) FROM deliv;",\n'
        '  "reasoning": "Count delivered orders using CTE",\n'
        '  "assumptions": []\n'
        "}\n"
        "```"
    )

    result = parse_generated_json(raw)
    assert isinstance(result, GeneratedSQL)
    assert result.sql.startswith("WITH deliv AS")
    assert result.assumptions == []


def test_parse_generated_json_invalid_json_raises_format_error() -> None:
    """Prove GenerationFormatError is raised when model returns non-JSON or invalid syntax."""
    with pytest.raises(GenerationFormatError, match="Invalid JSON"):
        parse_generated_json("Here is your SQL: SELECT * FROM branches;")


def test_parse_generated_json_missing_keys_raises_format_error() -> None:
    """Prove GenerationFormatError is raised when required keys are omitted."""
    raw_missing_reasoning = json.dumps({
        "sql": "SELECT 1;",
        "assumptions": [],
    })
    with pytest.raises(GenerationFormatError, match="Missing required key 'reasoning'"):
        parse_generated_json(raw_missing_reasoning)


def test_parse_generated_json_disallows_non_select_queries() -> None:
    """Prove GenerationFormatError is raised when queries do not start with SELECT or WITH."""
    raw_delete = json.dumps({
        "sql": "DELETE FROM orders WHERE status = 'cancelled';",
        "reasoning": "Attempt to mutate data",
        "assumptions": [],
    })
    with pytest.raises(GenerationFormatError, match="must start with SELECT or WITH"):
        parse_generated_json(raw_delete)


def test_parse_generated_json_disallows_mutating_tokens() -> None:
    """Prove GenerationFormatError is raised if destructive SQL commands are present."""
    raw_drop = json.dumps({
        "sql": "SELECT * FROM orders; DROP TABLE branches;",
        "reasoning": "Dangerous injection",
        "assumptions": [],
    })
    with pytest.raises(GenerationFormatError, match="Disallowed mutating token detected"):
        parse_generated_json(raw_drop)


def test_load_seed_examples() -> None:
    """Prove 6 few-shot seed examples load successfully from evals/seed_examples.json."""
    examples = load_seed_examples()
    assert len(examples) == 6
    for ex in examples:
        assert "question" in ex and len(ex["question"]) > 0
        assert "sql" in ex and ex["sql"].startswith("SELECT")
        assert "reasoning" in ex
        assert "assumptions" in ex

    formatted = format_few_shot_examples(examples)
    assert "Example 1:" in formatted
    assert "Example 6:" in formatted


def test_generate_sql_with_fake_provider() -> None:
    """Prove generate_sql successfully invokes provider, formats prompt, and parses result."""
    canned_payload = json.dumps({
        "sql": "SELECT b.city, SUM(p.amt) AS total_revenue FROM branches b JOIN orders o ON b.branch_id = o.branch_id JOIN payments p ON o.order_id = p.order_id WHERE p.status = 'paid' GROUP BY b.city ORDER BY total_revenue DESC LIMIT 200;",
        "reasoning": "Sum payments for paid orders grouped by branch city",
        "assumptions": ["Revenue includes only paid transactions"],
    })

    fake_provider = FakeProvider(
        canned_response=canned_payload,
        model="fake-sql-generator-v1",
    )

    dummy_context = RetrievedContext(
        question="revenue by city",
        tables=["branches", "orders", "payments"],
        columns={"branches": [{"name": "city", "description": "city", "sample_values": [], "synonyms": []}]},
        metrics=[{"name": "revenue", "description": "sum of paid payments", "sql_expression": "SUM(p.amt)"}],
        join_paths=["orders.branch_id = branches.branch_id", "payments.order_id = orders.order_id"],
    )

    result = generate_sql(
        question="revenue by city",
        context=dummy_context,
        history=[{"role": "user", "content": "Hello"}],
        provider=fake_provider,
    )

    assert isinstance(result, GeneratedSQL)
    assert "SUM(p.amt) AS total_revenue" in result.sql
    assert result.reasoning == "Sum payments for paid orders grouped by branch city"
    assert result.assumptions == ["Revenue includes only paid transactions"]
    assert len(fake_provider.call_history) == 1
    assert "revenue by city" in fake_provider.call_history[0]["user"]


@pytest.mark.live
def test_live_smoke_sql_generator() -> None:
    """Live smoke test invoking the LLM provider, skipped by default if GROQ_API_KEY is not set."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or not api_key.strip():
        pytest.skip("GROQ_API_KEY is not configured in the environment; live smoke test skipped")

    from app.agent.generator import generate_sql
    context = (
        "### Relevant Tables (branches, orders, payments)\n"
        "#### Table: `branches`\n"
        "- `branch_id` [PK]: Unique numeric branch identifier\n"
        "- `city`: City where branch is located\n"
        "#### Table: `orders`\n"
        "- `order_id` [PK]: Order identifier\n"
        "- `branch_id` [FK]: Branch identifier\n"
        "#### Table: `payments`\n"
        "- `payment_id` [PK]: Payment identifier\n"
        "- `order_id` [FK]: Order identifier\n"
        "- `amt`: Amount paid in INR\n"
        "### Matching Semantic Metrics\n"
        "- revenue: sum of paid payment amounts (SQL: COALESCE(SUM(p.amt), 0.00))\n"
        "### Join Paths\n"
        "- orders.branch_id = branches.branch_id\n"
        "- payments.order_id = orders.order_id"
    )

    result = generate_sql(
        question="What is our total revenue by city?",
        context=context,
    )

    print("\n--- LIVE SMOKE TEST RESULT ---")
    print(f"SQL: {result.sql}")
    print(f"Reasoning: {result.reasoning}")
    print(f"Assumptions: {result.assumptions}")
    print("------------------------------\n")

    assert result.sql.upper().startswith("SELECT") or result.sql.upper().startswith("WITH")
    assert len(result.reasoning) > 0
