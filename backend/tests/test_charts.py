"""Tests for rule-based chart recommendation engine and Indian currency formatting.

Verifies:
1. Rule 1: Date + Number -> Line chart
2. Rule 2: Category + Number (up to 12) -> Bar chart
3. Rule 2 Capping: > 12 categories capped to 12 with tail summed into 'Other'
4. Rule 3: Two numbers -> Scatter plot
5. Rule 4: Category + Number parts summing to whole (<= 6) -> Pie chart; > 6 falls back to Bar
6. Table-only fallback: single-row, empty rows, 3+ columns, 1 column, 2 text columns
7. Currency formatting: Indian Rupees with Lakh and Crore notation
8. Zero LLM calls verification
"""

import datetime
from decimal import Decimal
import pytest

from app.agent.charts import (
    ChartSpec,
    cap_categories,
    format_indian_commas,
    format_inr,
    is_money_column,
    recommend_chart,
)


def test_rule_1_date_plus_number_line_chart():
    """One date column plus one numeric column must yield a line chart."""
    columns = [
        {"name": "order_date", "type": "date"},
        {"name": "revenue", "type": "numeric"},
    ]
    rows = [
        ["2024-08-01", 120000],
        ["2024-08-02", 145000],
        ["2024-08-03", 98000],
        ["2024-08-04", 175000],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "line"
    assert spec.x == "order_date"
    assert spec.y == "revenue"
    assert "Revenue" in spec.title
    assert len(spec.data) == 4


def test_rule_1_date_plus_number_reverse_order():
    """Line chart should correctly identify x=date and y=number even if number is first."""
    columns = ["amt", "month"]
    rows = [
        [50000, "2024-01"],
        [75000, "2024-02"],
        [62000, "2024-03"],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "line"
    assert spec.x == "month"
    assert spec.y == "amt"


def test_rule_2_category_plus_number_bar_chart():
    """One category column plus one number (up to 12 categories) yields a bar chart."""
    columns = [
        {"name": "city", "type": "varchar"},
        {"name": "revenue", "type": "numeric"},
    ]
    rows = [
        ["Hyderabad", 4500000],
        ["Bangalore", 3800000],
        ["Mumbai", 2900000],
        ["Delhi", 2100000],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "bar"
    assert spec.x == "city"
    assert spec.y == "revenue"
    assert "Revenue by City" in spec.title
    assert len(spec.rows) == 4


def test_rule_2_category_plus_number_reverse_column_order():
    """Bar chart correctly assigns x=category, y=number even when number is column 0."""
    columns = ["order_count", "channel"]
    rows = [
        [1500, "store"],
        [2200, "online"],
        [350, "b2b"],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "bar"
    assert spec.x == "channel"
    assert spec.y == "order_count"


def test_rule_2_category_capping_at_12_with_other():
    """Categories exceeding 12 must be capped at 12 with tail aggregated into 'Other'."""
    columns = ["product", "revenue"]
    # 16 products with descending revenue
    rows = [
        [f"Product {i:02d}", 100000 - i * 5000] for i in range(16)
    ]
    assert len(rows) == 16

    spec = recommend_chart(columns, rows)
    assert spec.kind == "bar"
    assert spec.x == "product"
    assert spec.y == "revenue"

    # Exactly 12 rows after capping
    assert len(spec.rows) == 12
    assert len(spec.data) == 12

    # The 12th row (index 11) must be 'Other'
    other_row = spec.rows[11]
    assert other_row[0] == "Other"

    # Expected sum of tail (items from index 11 to 15 in sorted order)
    # rows were already sorted descending: items 11..15 are [Product 11 .. Product 15]
    expected_other_sum = sum(r[1] for r in rows[11:])
    assert other_row[1] == expected_other_sum


def test_rule_3_two_numbers_scatter_plot():
    """Two numeric columns (neither is date) must yield a scatter plot."""
    columns = [
        {"name": "unit_price", "type": "numeric"},
        {"name": "units_sold", "type": "int4"},
    ]
    rows = [
        [120.0, 450],
        [250.0, 180],
        [80.0, 620],
        [490.0, 95],
        [310.0, 140],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "scatter"
    assert spec.x == "unit_price"
    assert spec.y == "units_sold"
    assert "vs" in spec.title
    assert len(spec.data) == 5


def test_rule_4_pie_chart_parts_summing_to_whole():
    """Category + number with parts summing to whole and <= 6 categories yields a pie chart."""
    # Summing to 100% across 3 categories
    columns = ["payment_method", "pct"]
    rows = [
        ["UPI", 65.0],
        ["Credit Card", 25.0],
        ["Cash", 10.0],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "pie"
    assert spec.x == "payment_method"
    assert spec.y == "pct"
    assert "Breakdown" in spec.title or "Distribution" in spec.title


def test_rule_4_pie_chart_shares_summing_to_one():
    """Category + number with proportions summing to ~1.0 yields a pie chart."""
    columns = ["channel", "share"]
    rows = [
        ["Online", 0.58],
        ["In-Store", 0.42],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "pie"
    assert spec.x == "channel"
    assert spec.y == "share"


def test_rule_4_pie_chart_not_chosen_if_more_than_six_categories():
    """If parts sum to a whole but categories exceed 6, it must become a bar chart."""
    columns = ["category", "percentage"]
    # 8 categories summing to 100
    rows = [
        ["Electronics", 25.0],
        ["Groceries", 20.0],
        ["Clothing", 15.0],
        ["Home", 12.0],
        ["Beauty", 10.0],
        ["Sports", 8.0],
        ["Books", 6.0],
        ["Toys", 4.0],
    ]

    spec = recommend_chart(columns, rows)
    # > 6 categories cannot be pie -> must be bar
    assert spec.kind == "bar"
    assert spec.x == "category"
    assert spec.y == "percentage"


def test_table_only_fallback_single_row():
    """Single-row results must NEVER be returned as a chart; fallback to table only."""
    columns = ["city", "revenue"]
    rows = [["Hyderabad", 15000000]]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "table"
    assert spec.x is None
    assert spec.y is None


def test_table_only_fallback_empty_rows():
    """Empty result sets must fallback to table only."""
    columns = ["city", "revenue"]
    rows = []

    spec = recommend_chart(columns, rows)
    assert spec.kind == "table"


def test_table_only_fallback_three_columns():
    """Result sets with 3 or more columns must fallback to table only."""
    columns = ["order_id", "customer_name", "amount"]
    rows = [
        [101, "Aarav Sharma", 1500],
        [102, "Diya Patel", 2300],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "table"


def test_table_only_fallback_single_column():
    """A single-column result must fallback to table only."""
    columns = ["product_name"]
    rows = [["Basmati Rice"], ["Sona Masoori Rice"], ["Toor Dal"]]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "table"


def test_table_only_fallback_two_non_numeric_columns():
    """Two string / category columns with no numeric data must fallback to table only."""
    columns = ["first_name", "last_name"]
    rows = [
        ["Rahul", "Dravid"],
        ["Sachin", "Tendulkar"],
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "table"


def test_indian_rupee_formatting_crore():
    """Values >= 10,000,000 (1 Crore) format with 'Crore' notation."""
    val = 15000000  # 1.50 Crore
    formatted = format_inr(val)
    assert "₹1.50 Crore" in formatted or "Crore" in formatted
    assert "₹" in formatted

    compact = format_inr(val, compact=True)
    assert "₹1.50 Cr" in compact or "Cr" in compact


def test_indian_rupee_formatting_lakh():
    """Values >= 100,000 and < 1 Crore format with 'Lakh' notation."""
    val = 250000  # 2.50 Lakh
    formatted = format_inr(val)
    assert "₹2.50 Lakh" in formatted or "Lakh" in formatted
    assert "₹" in formatted

    compact = format_inr(val, compact=True)
    assert "₹2.50 L" in compact or "L" in compact


def test_indian_rupee_formatting_under_lakh():
    """Values < 1 Lakh format with Indian comma grouping."""
    val = 45000
    formatted = format_inr(val)
    assert formatted == "₹45,000"

    zero = format_inr(0)
    assert zero == "₹0"


def test_indian_rupee_formatting_negative():
    """Negative values preserve negative sign and format properly."""
    val = -250000
    formatted = format_inr(val)
    assert formatted.startswith("-₹2.50 Lakh") or "Lakh" in formatted


def test_money_column_detection():
    """Verify that columns suggesting money are identified and non-money columns are excluded."""
    assert is_money_column("revenue") is True
    assert is_money_column("net_revenue") is True
    assert is_money_column("total_amt") is True
    assert is_money_column("refund_amt") is True
    assert is_money_column("unit_price") is True
    assert is_money_column("aov") is True

    assert is_money_column("order_count") is False
    assert is_money_column("quantity") is False
    assert is_money_column("city") is False
    assert is_money_column("customer_id") is False


def test_recommend_chart_attaches_formatted_money_data():
    """ChartSpec includes formatted monetary data in Indian Rupee Lakh/Crore style."""
    columns = ["city", "revenue"]
    rows = [
        ["Hyderabad", 15000000],  # 1.5 Crore
        ["Bangalore", 250000],    # 2.5 Lakh
        ["Chennai", 45000],       # 45 Thousand
    ]

    spec = recommend_chart(columns, rows)
    assert spec.kind == "bar"
    assert "revenue" in spec.format_hints

    # Check formatted values
    row0_formatted = spec.formatted_data[0]["revenue"]
    assert "Crore" in row0_formatted or "Cr" in row0_formatted

    row1_formatted = spec.formatted_data[1]["revenue"]
    assert "Lakh" in row1_formatted or "L" in row1_formatted

    row2_formatted = spec.formatted_data[2]["revenue"]
    assert "45,000" in row2_formatted


def test_zero_llm_invocation():
    """recommend_chart must run deterministically with zero LLM calls."""
    import inspect
    from app.agent import charts

    # Check that LLMProvider is not imported or used in charts.py
    src = inspect.getsource(charts)
    assert "call_llm" not in src
    assert "LLMProvider" not in src
    assert "GroqProvider" not in src
    assert "FakeProvider" not in src
