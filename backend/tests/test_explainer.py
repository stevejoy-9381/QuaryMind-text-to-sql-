"""Tests for plain-English result explanations, SQL step explanations, and number grounding.

Verifies:
1. explain_result produces 2 to 4 sentence summaries quoting real data numbers, assumptions, and truncation.
2. Large results (>20 rows) are never sent in full to the LLM; summarized with Python-computed aggregates.
3. explain_sql breaks down SQL into numbered plain-English steps.
4. Automated check: verify_numbers_grounded proves all numbers in the explanation exist in the data.
5. Automatic check catches hallucinated/invented numbers.
"""

from decimal import Decimal
import json
import pytest

from app.agent.explainer import (
    compute_python_aggregates,
    explain_result,
    explain_sql,
    extract_numbers_from_text,
    summarize_result_for_llm,
    verify_numbers_grounded,
)
from app.agent.llm import FakeProvider, LLMResult
from app.db.executor import ExecutionResult, execute_sql


def test_explain_result_sentence_length_and_grounding() -> None:
    """Verify explain_result produces 2 to 4 sentences and only quotes real numbers."""
    question = "What is the total revenue by city?"
    sql = "SELECT city, SUM(amount) AS total_revenue FROM branches JOIN payments GROUP BY 1;"
    result = {
        "columns": [{"name": "city", "type": "text"}, {"name": "total_revenue", "type": "numeric"}],
        "rows": [
            ["Hyderabad", 3366524.20],
            ["Bengaluru", 2850410.50],
            ["Chennai", 1920100.00],
        ],
        "row_count": 3,
        "truncated": False,
    }
    assumptions = ["Assumed delivered orders only", "Excluded refunded payments"]

    explanation = explain_result(
        question=question,
        sql=sql,
        result=result,
        assumptions=assumptions,
    )

    # 1. Verify sentence length: 2 to 4 sentences
    sentences = [s.strip() for s in explanation.replace("\n", " ").split(". ") if s.strip()]
    assert 2 <= len(sentences) <= 4, f"Expected 2-4 sentences, got {len(sentences)}: {explanation}"

    # 2. Verify numbers are grounded in the data or arithmetic
    is_grounded, ungrounded = verify_numbers_grounded(explanation, result, assumptions=assumptions)
    assert is_grounded, f"Found ungrounded numbers: {ungrounded} in '{explanation}'"

    # 3. Verify assumptions are stated
    assert "assumed" in explanation.lower() or "refunded" in explanation.lower() or "delivered" in explanation.lower()


def test_explain_result_large_result_capped_at_20_rows() -> None:
    """Verify result sets >20 rows never send full rows to prompt; Python aggregates are computed."""
    # Generate 50 rows of data
    rows = [[f"Product_{i}", 100 + i * 10, round(50.0 + i * 2.5, 2)] for i in range(1, 51)]
    cols = [{"name": "product_name", "type": "text"}, {"name": "units_sold", "type": "int"}, {"name": "revenue", "type": "numeric"}]
    result = {
        "columns": cols,
        "rows": rows,
        "row_count": 50,
        "truncated": False,
    }

    # 1. Verify prompt summary contains at most 20 rows
    prompt_summary = summarize_result_for_llm(result)
    assert "Sample Rows (First 20 of 50):" in prompt_summary
    assert "20. product_name: Product_20" in prompt_summary
    assert "21. product_name: Product_21" not in prompt_summary

    # 2. Verify Python-computed aggregates are appended
    assert "Python-Computed Aggregates Across ALL 50 Rows:" in prompt_summary
    assert "units_sold: Total = 17750" in prompt_summary

    # 3. Verify Python aggregates function directly
    dict_rows = [dict(zip(["product_name", "units_sold", "revenue"], r)) for r in rows]
    aggs = compute_python_aggregates(dict_rows)
    assert aggs["units_sold"]["total"] == 17750
    assert aggs["units_sold"]["count"] == 50
    assert aggs["revenue"]["total"] == round(sum(r[2] for r in rows), 2)

    # 4. Generate explanation and verify grounding
    explanation = explain_result("Show sales for all products", "SELECT ...", result)
    is_grounded, ungrounded = verify_numbers_grounded(explanation, result)
    assert is_grounded, f"Ungrounded numbers found: {ungrounded}"


def test_explain_result_truncation_warning() -> None:
    """Verify truncation warning is explicitly present when result is truncated."""
    result = {
        "columns": [{"name": "order_id", "type": "int"}, {"name": "amount", "type": "numeric"}],
        "rows": [[101, 500.0], [102, 650.0]],
        "row_count": 200,
        "truncated": True,
    }

    explanation = explain_result(
        question="List orders",
        sql="SELECT order_id, amount FROM orders LIMIT 200;",
        result=result,
    )

    explanation_lower = explanation.lower()
    assert "truncated" in explanation_lower or "capped" in explanation_lower or "limit" in explanation_lower
    assert "200" in explanation


def test_explain_sql_numbered_steps() -> None:
    """Verify explain_sql outputs clear numbered plain-English steps."""
    sql = """
    SELECT 
        b.name AS branch_name,
        ROUND(SUM(p.amount)::numeric, 2) AS total_revenue
    FROM orders o
    JOIN branches b ON o.branch_id = b.branch_id
    JOIN payments p ON o.order_id = p.order_id
    WHERE o.status = 'delivered'
      AND p.status = 'paid'
    GROUP BY b.name
    ORDER BY total_revenue DESC
    LIMIT 10;
    """

    steps_text = explain_sql(sql)

    # Must be numbered steps ('1. ...', '2. ...')
    assert "1. " in steps_text
    assert "2. " in steps_text
    assert "orders" in steps_text.lower()
    assert "branches" in steps_text.lower() or "branch" in steps_text.lower()
    assert "limit" in steps_text.lower() or "top" in steps_text.lower()


def test_automatic_number_verification_rejects_hallucinations() -> None:
    """Prove verify_numbers_grounded catches invented/hallucinated numbers."""
    result = {
        "columns": [{"name": "branch_id", "type": "int"}, {"name": "revenue", "type": "numeric"}],
        "rows": [[1, 50000.00], [2, 75000.00]],
        "row_count": 2,
        "truncated": False,
    }

    # Valid grounded explanation
    valid_text = "The query returned 2 branches. Branch 1 achieved 50000.00 in revenue while Branch 2 generated 75000.00."
    is_valid, ungrounded = verify_numbers_grounded(valid_text, result)
    assert is_valid
    assert len(ungrounded) == 0

    # Hallucinated explanation with invented number 999999.99
    hallucinated_text = "The query returned 2 branches with a total of 999999.99 in revenue."
    is_valid_bad, ungrounded_bad = verify_numbers_grounded(hallucinated_text, result)
    assert not is_valid_bad
    assert 999999.99 in ungrounded_bad


def test_live_sample_explanations() -> None:
    """Generate 2 live explanations from the demo PostgreSQL database and print them."""
    # Query 1: Top 3 branches by revenue
    sql1 = """
    SELECT 
        b.name AS branch_name,
        b.city,
        ROUND(SUM(oi.qty * oi.unit_price_at_sale)::numeric, 2) AS total_revenue
    FROM orders o
    JOIN branches b ON o.branch_id = b.branch_id
    JOIN order_items oi ON o.order_id = oi.order_id
    GROUP BY b.name, b.city
    ORDER BY total_revenue DESC
    LIMIT 3;
    """
    res1 = execute_sql(sql1)
    assert isinstance(res1, ExecutionResult)
    assert res1.row_count == 3

    exp1 = explain_result(
        question="What are the top 3 branches by revenue?",
        sql=sql1,
        result=res1,
        assumptions=["Calculated gross merchandise value (qty * unit price)"],
    )
    sql_steps1 = explain_sql(sql1)

    # Query 2: Electronics category revenue by month in Hyderabad
    sql2 = """
    SELECT 
        to_char(o.order_ts, 'YYYY-MM') AS month,
        ROUND(SUM(oi.qty * oi.unit_price_at_sale)::numeric, 2) AS electronics_revenue
    FROM orders o
    JOIN branches b ON o.branch_id = b.branch_id
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN products p ON oi.product_id = p.product_id
    WHERE b.city = 'Hyderabad'
      AND p.category_id = 8
      AND o.order_ts >= '2024-07-01'
      AND o.order_ts < '2024-10-01'
    GROUP BY 1
    ORDER BY 1;
    """
    res2 = execute_sql(sql2)
    assert isinstance(res2, ExecutionResult)
    assert res2.row_count == 3

    exp2 = explain_result(
        question="What was the monthly electronics revenue in Hyderabad from July to September 2024?",
        sql=sql2,
        result=res2,
        assumptions=["Scored category_id = 8 for Electronics"],
    )
    sql_steps2 = explain_sql(sql2)

    # Verify both explanations pass automated number grounding
    is_grounded1, ungrounded1 = verify_numbers_grounded(exp1, res1, assumptions=["Calculated gross merchandise value (qty * unit price)"])
    assert is_grounded1, f"Sample 1 had ungrounded numbers: {ungrounded1}"

    is_grounded2, ungrounded2 = verify_numbers_grounded(exp2, res2, assumptions=["Scored category_id = 8 for Electronics"])
    assert is_grounded2, f"Sample 2 had ungrounded numbers: {ungrounded2}"

    print("\n" + "=" * 70)
    print("SAMPLE EXPLANATION 1:")
    print("Question: What are the top 3 branches by revenue?")
    print("Result Explanation:")
    print(exp1)
    print("\nSQL Steps Explanation:")
    print(sql_steps1)
    print("=" * 70)

    print("\n" + "=" * 70)
    print("SAMPLE EXPLANATION 2:")
    print("Question: What was the monthly electronics revenue in Hyderabad from July to September 2024?")
    print("Result Explanation:")
    print(exp2)
    print("\nSQL Steps Explanation:")
    print(sql_steps2)
    print("=" * 70 + "\n")
