"""Unit tests for unified LLM provider, caching, exponential backoff, and prompt templates.

All tests run completely offline with zero network connectivity.
No external LLM endpoints are invoked.
"""

from unittest.mock import MagicMock
import pytest
from groq import RateLimitError

from app.agent.llm import (
    FakeProvider,
    GroqProvider,
    InMemoryLLMCache,
    LLMProvider,
    LLMResult,
)
from app.agent import prompts


def test_fake_provider_completion() -> None:
    """Prove FakeProvider returns canned LLMResult with token counts and latency."""
    canned = "SELECT branch_id, name, city FROM branches;"
    provider = FakeProvider(
        canned_response=canned,
        model="charminar-mock-llm",
        simulated_latency_ms=18.4,
        simulated_input_tokens=65,
        simulated_output_tokens=14,
    )

    assert isinstance(provider, LLMProvider)
    result = provider.complete(
        system="You are Charminar SQL Bot",
        user="List branches",
        temperature=0.0,
        max_tokens=100,
    )

    assert isinstance(result, LLMResult)
    assert result.text == canned
    assert result.input_tokens == 65
    assert result.output_tokens == 14
    assert result.latency_ms == 18.4
    assert result.model == "charminar-mock-llm"
    assert len(provider.call_history) == 1
    assert provider.call_history[0]["user"] == "List branches"


def test_in_memory_cache_deduplication() -> None:
    """Prove InMemoryLLMCache avoids redundant inference calls across identical prompt tuples."""
    cache = InMemoryLLMCache()
    provider = FakeProvider(
        canned_response="SELECT COUNT(*) FROM orders;",
        cache=cache,
    )

    system = "You are a retail SQL generator."
    user = "How many orders were placed?"
    temp = 0.0

    # Call 1: Cache miss, executed by provider
    result1 = provider.complete(system=system, user=user, temperature=temp)
    assert len(provider.call_history) == 1
    assert len(cache) == 1

    # Call 2: Exact duplicate query -> cache hit, call_history remains length 1
    result2 = provider.complete(system=system, user=user, temperature=temp)
    assert len(provider.call_history) == 1
    assert result1.text == result2.text
    assert result1.input_tokens == result2.input_tokens

    # Call 3: Different temperature -> cache miss, executed by provider
    result3 = provider.complete(system=system, user=user, temperature=0.7)
    assert len(provider.call_history) == 2
    assert len(cache) == 2

    # Clear cache
    cache.clear()
    assert len(cache) == 0


def test_groq_provider_missing_key_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prove GroqProvider raises ValueError when GROQ_API_KEY is absent."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    provider = GroqProvider(api_key="")

    with pytest.raises(ValueError, match="GROQ_API_KEY is not set"):
        provider.complete(system="sys", user="usr")


def test_groq_provider_retry_with_exponential_backoff() -> None:
    """Prove GroqProvider retries on rate limits up to max_retries with backoff."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content="SELECT 42;"))
    ]
    mock_response.usage = MagicMock(prompt_tokens=50, completion_tokens=10)

    # Fail twice with RateLimitError, then succeed on 3rd attempt
    rate_limit_error = RateLimitError(
        message="Rate limit reached",
        response=MagicMock(status_code=429, headers={}),
        body={"error": {"message": "Rate limit reached"}},
    )
    mock_client.chat.completions.create.side_effect = [
        rate_limit_error,
        rate_limit_error,
        mock_response,
    ]

    provider = GroqProvider(
        api_key="gsk_test_mock_key",
        client=mock_client,
        initial_backoff_sec=0.001,  # Fast backoff for instant testing
        max_retries=3,
    )

    result = provider.complete(system="System test", user="User test", temperature=0.0)

    assert result.text == "SELECT 42;"
    assert result.input_tokens == 50
    assert result.output_tokens == 10
    assert mock_client.chat.completions.create.call_count == 3


def test_groq_provider_exceeds_max_retries() -> None:
    """Prove GroqProvider re-raises RateLimitError when 4 consecutive failures occur."""
    mock_client = MagicMock()
    rate_limit_error = RateLimitError(
        message="Persistent rate limit exceeded",
        response=MagicMock(status_code=429, headers={}),
        body={"error": {"message": "Rate limit exceeded"}},
    )
    mock_client.chat.completions.create.side_effect = rate_limit_error

    provider = GroqProvider(
        api_key="gsk_test_mock_key",
        client=mock_client,
        initial_backoff_sec=0.001,
        max_retries=3,
    )

    with pytest.raises(RateLimitError):
        provider.complete(system="System test", user="User test")

    # 1 initial call + 3 retries = 4 total calls
    assert mock_client.chat.completions.create.call_count == 4


def test_prompt_templates_defined_and_placeholders() -> None:
    """Prove all prompt constants exist and format placeholders without error."""
    # 1. ROUTER
    assert isinstance(prompts.ROUTER, str) and len(prompts.ROUTER) > 0
    formatted_router = prompts.ROUTER.format(
        user_query="What was our total revenue last month?",
        tables_summary="orders, order_items, payments",
    )
    assert "What was our total revenue last month?" in formatted_router

    # 2. SQL_GENERATOR
    assert isinstance(prompts.SQL_GENERATOR, str) and len(prompts.SQL_GENERATOR) > 0
    formatted_gen = prompts.SQL_GENERATOR.format(
        user_query="Show top 5 branches by revenue",
        schema_ddl="CREATE TABLE branches ...",
        metrics_context="revenue: sum(paid)",
        glossary_context="branch_id: branch primary key",
    )
    assert "Show top 5 branches by revenue" in formatted_gen

    # 3. SQL_REPAIR
    assert isinstance(prompts.SQL_REPAIR, str) and len(prompts.SQL_REPAIR) > 0
    formatted_repair = prompts.SQL_REPAIR.format(
        failed_sql="SELECT bad_col FROM orders;",
        error_message="column bad_col does not exist",
        schema_ddl="CREATE TABLE orders ...",
    )
    assert "bad_col" in formatted_repair

    # 4. CLARIFIER
    assert isinstance(prompts.CLARIFIER, str) and len(prompts.CLARIFIER) > 0
    formatted_clarifier = prompts.CLARIFIER.format(
        user_query="Show active customers",
        ambiguity_reason="Unspecified timeframe",
        candidate_interpretations="1) Ordered in last 90 days, 2) Signed up in last 90 days",
    )
    assert "Show active customers" in formatted_clarifier

    # 5. PLANNER
    assert isinstance(prompts.PLANNER, str) and len(prompts.PLANNER) > 0
    formatted_planner = prompts.PLANNER.format(
        user_query="Find top customer per city",
        available_tables="customers, orders, payments",
        available_metrics="revenue",
    )
    assert "Find top customer per city" in formatted_planner

    # 6. EXPLAINER
    assert isinstance(prompts.EXPLAINER, str) and len(prompts.EXPLAINER) > 0
    formatted_explainer = prompts.EXPLAINER.format(
        user_query="What is our AOV?",
        sql_query="SELECT 450.50 AS aov;",
        result_summary="AOV is 450.50 INR across 38,000 delivered orders",
    )
    assert "450.50" in formatted_explainer
