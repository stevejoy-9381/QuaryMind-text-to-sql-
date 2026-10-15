"""Rule-based heuristic chart recommendation engine.

Selects the optimal chart specification (line, bar, scatter, pie, table)
from the shape and data types of query results without invoking an LLM.
Enforces category capping (max 12 with 'Other') and Indian Rupee formatting
(Lakh / Crore) for monetary columns.
"""

from dataclasses import dataclass, field
import datetime
from decimal import Decimal
import re
from typing import Any, Optional, Union

# Monetary keywords for detecting currency columns
MONEY_KEYWORDS = {
    "revenue", "net_revenue", "gross_revenue", "sales", "amt", "amount",
    "price", "cost", "total_amt", "total_amount", "refund_amt", "refund",
    "unit_price", "aov", "spend", "fee", "fees", "discount", "margin",
    "salary", "income", "profit", "inr", "rupee", "rupees", "balance",
    "total_sales", "turnover", "collected_revenue", "subtotal"
}

# Share / percentage keywords indicating parts summing to a whole
PARTS_OF_WHOLE_KEYWORDS = {
    "pct", "percent", "percentage", "share", "ratio", "proportion",
    "fraction", "split", "distribution"
}

# Date / time keywords for detecting temporal columns
DATE_KEYWORDS = {
    "date", "month", "year", "day", "time", "week", "timestamp",
    "period", "created_at", "delivered_at", "updated_at", "ordered_at",
    "year_month", "quarter"
}


@dataclass
class ChartSpec:
    """Recommended visualization specification for query results.
    
    Attributes:
        kind: Chart visualization type: "line", "bar", "scatter", "pie", or "table".
        x: Primary category, date, or independent variable column name.
        y: Dependent numeric metric column name(s).
        series: Optional grouping / series column name for multi-series charts.
        title: Clean, human-readable chart title.
        data: Capped and processed rows as a list of dictionaries (JSON friendly).
        rows: Capped and processed rows as raw value lists.
        columns: List of column names in the output.
        formatted_data: Rows with monetary columns formatted in Indian Rupee Lakh/Crore style.
        format_hints: Mapping of column names to formatting hints (e.g. "inr_lakh_crore").
    """
    kind: str
    x: Optional[str] = None
    y: Optional[Union[str, list[str]]] = None
    series: Optional[str] = None
    title: str = ""
    data: list[dict[str, Any]] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    formatted_data: list[dict[str, Any]] = field(default_factory=list)
    format_hints: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert ChartSpec to serializable dictionary."""
        return {
            "kind": self.kind,
            "x": self.x,
            "y": self.y,
            "series": self.series,
            "title": self.title,
            "data": self.data,
            "rows": self.rows,
            "columns": self.columns,
            "formatted_data": self.formatted_data,
            "format_hints": self.format_hints,
        }


def is_money_column(col_name: str) -> bool:
    """Return True if column name suggests monetary values."""
    if not col_name:
        return False
    name_clean = col_name.lower().strip()
    if name_clean in MONEY_KEYWORDS:
        return True
    tokens = [t for t in re.split(r"[_\s\-.]+", name_clean) if t]
    for token in tokens:
        if token in MONEY_KEYWORDS:
            return True
    return False


def is_part_of_whole_column(col_name: str) -> bool:
    """Return True if column name suggests parts summing to a whole."""
    if not col_name:
        return False
    name_clean = col_name.lower().strip()
    if name_clean in PARTS_OF_WHOLE_KEYWORDS:
        return True
    tokens = [t for t in re.split(r"[_\s\-.]+", name_clean) if t]
    for token in tokens:
        if token in PARTS_OF_WHOLE_KEYWORDS:
            return True
    return False


def format_inr(
    val: Union[int, float, Decimal, None],
    compact: bool = False,
    include_symbol: bool = True,
    decimals: int = 2,
) -> str:
    """Format a monetary amount in Indian Rupees with Lakh and Crore notation.
    
    Rules:
        - >= 1 Crore (10,000,000 / 10^7): e.g. 15,000,000 -> "₹1.50 Crore" ("₹1.50 Cr" if compact)
        - >= 1 Lakh (100,000 / 10^5) and < 1 Crore: e.g. 250,000 -> "₹2.50 Lakh" ("₹2.50 L" if compact)
        - < 1 Lakh: e.g. 45,000 -> "₹45,000"
        - 0 -> "₹0"
    
    Args:
        val: Numeric value or Decimal.
        compact: If True, uses 'Cr' and 'L' instead of 'Crore' and 'Lakh'.
        include_symbol: If True, prepends the Rupee symbol '₹'.
        decimals: Number of decimal places for Crore/Lakh fractions.
    """
    if val is None:
        return ""
    try:
        num = float(val)
    except (ValueError, TypeError):
        return str(val)

    prefix = "₹" if include_symbol else ""
    is_negative = num < 0
    abs_num = abs(num)

    if abs_num == 0:
        return f"{prefix}0"

    # Crore (10^7 = 1,00,00,000)
    if abs_num >= 10_000_000:
        unit = "Cr" if compact else "Crore"
        scaled = abs_num / 10_000_000.0
        formatted = f"{prefix}{scaled:.{decimals}f} {unit}"
    # Lakh (10^5 = 1,00,000)
    elif abs_num >= 100_000:
        unit = "L" if compact else "Lakh"
        scaled = abs_num / 100_000.0
        formatted = f"{prefix}{scaled:.{decimals}f} {unit}"
    # Less than 1 Lakh: Indian comma grouping
    else:
        formatted = f"{prefix}{format_indian_commas(abs_num, decimals=decimals if isinstance(val, float) and val % 1 != 0 else 0)}"

    if is_negative:
        return f"-{formatted}"
    return formatted


def format_indian_commas(val: Union[int, float], decimals: int = 0) -> str:
    """Format a number using Indian comma grouping system (e.g. 1,50,000)."""
    try:
        num = float(val)
    except (ValueError, TypeError):
        return str(val)

    if decimals > 0:
        int_part = int(abs(num))
        dec_part = f"{abs(num) - int_part:.{decimals}f}"[1:]
    else:
        int_part = int(round(abs(num)))
        dec_part = ""

    s = str(int_part)
    if len(s) <= 3:
        formatted_int = s
    else:
        last3 = s[-3:]
        remaining = s[:-3]
        groups = []
        while remaining:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        groups.reverse()
        formatted_int = ",".join(groups) + "," + last3

    res = formatted_int + dec_part
    return f"-{res}" if num < 0 else res


def _clean_column_meta(columns: Any) -> list[dict[str, str]]:
    """Normalize input columns into list of {'name': str, 'type': str}."""
    result: list[dict[str, str]] = []
    if not columns:
        return result

    for col in columns:
        if isinstance(col, dict):
            name = str(col.get("name", "")).strip()
            ctype = str(col.get("type", "")).strip().lower()
            result.append({"name": name, "type": ctype})
        elif isinstance(col, (list, tuple)) and len(col) >= 2:
            result.append({"name": str(col[0]).strip(), "type": str(col[1]).strip().lower()})
        else:
            result.append({"name": str(col).strip(), "type": ""})
    return result


def _normalize_rows(rows: Any, col_names: list[str]) -> list[list[Any]]:
    """Normalize rows into list of lists."""
    if not rows:
        return []
    normalized: list[list[Any]] = []
    for r in rows:
        if isinstance(r, dict):
            normalized.append([r.get(c) for c in col_names])
        elif isinstance(r, (list, tuple)):
            normalized.append(list(r))
        else:
            normalized.append([r])
    return normalized


def _is_date_value(val: Any) -> bool:
    """Check if a sample value is a date or timestamp."""
    if val is None:
        return False
    if isinstance(val, (datetime.date, datetime.datetime)):
        return True
    if isinstance(val, str):
        val_str = val.strip()
        # ISO / Date patterns: 2024-08-15, 2024-08, 2024/08/15
        if re.match(r"^\d{4}[-/]\d{1,2}([-/]\d{1,2})?", val_str):
            return True
    return False


def _is_numeric_value(val: Any) -> bool:
    """Check if a value is numeric."""
    if val is None:
        return False
    if isinstance(val, (int, float, Decimal)):
        return True
    if isinstance(val, str):
        # Avoid treating date strings like '2024-08' or codes as numbers
        if "-" in val or "/" in val or ":" in val:
            return False
        try:
            float(val)
            return True
        except ValueError:
            return False
    return False


def _detect_column_kind(name: str, explicit_type: str, sample_values: list[Any]) -> str:
    """Detect whether a column is 'date', 'number', or 'category'.
    
    Returns:
        One of "date", "number", "category".
    """
    name_clean = name.lower()
    ctype = explicit_type.lower()

    # 1. Check Date / Time indicators
    date_types = {"date", "time", "timestamp", "timestamptz", "interval", "year"}
    if any(t in ctype for t in date_types):
        return "date"

    tokens = [t for t in re.split(r"[_\s\-.]+", name_clean) if t]
    if any(t in DATE_KEYWORDS for t in tokens):
        return "date"

    non_null_samples = [v for v in sample_values if v is not None]
    if non_null_samples and all(_is_date_value(v) for v in non_null_samples[:10]):
        return "date"

    # 2. Check Numeric indicators
    num_types = {"int", "float", "numeric", "decimal", "real", "double", "bigint", "smallint"}
    if any(t in ctype for t in num_types):
        return "number"

    if non_null_samples and all(_is_numeric_value(v) for v in non_null_samples[:10]):
        return "number"

    # 3. Otherwise treat as Category
    return "category"


def cap_categories(
    rows: list[list[Any]],
    cat_idx: int,
    val_idx: int,
    max_categories: int = 12,
    other_label: str = "Other",
) -> list[list[Any]]:
    """Cap rows to at most max_categories, grouping the remainder as other_label.
    
    Sorts descending by value so the top (max_categories - 1) items are preserved
    and the tail is summed into the other_label category.
    """
    if len(rows) <= max_categories:
        return rows

    # Sort rows by numeric value descending
    def get_val(r: list[Any]) -> float:
        try:
            v = r[val_idx]
            return float(v) if v is not None else 0.0
        except (ValueError, TypeError):
            return 0.0

    sorted_rows = sorted(rows, key=get_val, reverse=True)
    keep_count = max_categories - 1
    top_rows = sorted_rows[:keep_count]
    tail_rows = sorted_rows[keep_count:]

    # Sum up tail values
    other_sum = sum(get_val(r) for r in tail_rows)
    # Check if values are mostly integers
    is_int = all(isinstance(r[val_idx], int) for r in rows if r[val_idx] is not None)
    if is_int:
        other_sum = int(round(other_sum))

    other_row = list(top_rows[0])
    other_row[cat_idx] = other_label
    other_row[val_idx] = other_sum
    # Clear any other columns if present
    for i in range(len(other_row)):
        if i != cat_idx and i != val_idx:
            other_row[i] = None

    return top_rows + [other_row]


def _format_title(name: str) -> str:
    """Convert snake_case column name to readable title."""
    if not name:
        return ""
    words = name.replace("_", " ").split()
    return " ".join(w.capitalize() for w in words)


def recommend_chart(
    columns: Any,
    rows: Any,
    title: Optional[str] = None,
    is_part_of_whole: Optional[bool] = None,
    cap_max_categories: int = 12,
) -> ChartSpec:
    """Recommend the optimal chart specification based on result shape and data types.
    
    Rules:
        - len(rows) <= 1: Table only (DO NOT chart single-row results).
        - One date column + one number: line chart.
        - One category + one number with parts summing to a whole and <= 6 categories: pie chart.
        - One category + one number (up to 12 categories, or capped at 12): bar chart.
        - Two numbers: scatter plot.
        - Otherwise: table only.
    
    Categories are capped at 12 with the rest aggregated into 'Other'.
    Numbers in money columns are formatted in Indian Rupee Lakh/Crore style.
    """
    col_meta = _clean_column_meta(columns)
    col_names = [c["name"] for c in col_meta]
    norm_rows = _normalize_rows(rows, col_names)

    # Base table spec helper
    def make_table_spec(custom_title: Optional[str] = None) -> ChartSpec:
        tbl_title = custom_title or (title if title else "Table View")
        data_dicts = []
        fmt_dicts = []
        hints = {}
        for r in norm_rows:
            d = dict(zip(col_names, r))
            fd = dict(d)
            for c in col_names:
                if is_money_column(c):
                    hints[c] = "inr_lakh_crore"
                    if c in fd and fd[c] is not None:
                        fd[c] = format_inr(fd[c])
            data_dicts.append(d)
            fmt_dicts.append(fd)

        return ChartSpec(
            kind="table",
            x=None,
            y=None,
            series=None,
            title=tbl_title,
            data=data_dicts,
            rows=norm_rows,
            columns=col_names,
            formatted_data=fmt_dicts,
            format_hints=hints,
        )

    # 1. Hard Constraint: DO NOT return a chart for single-row or empty results
    if len(norm_rows) <= 1:
        return make_table_spec(custom_title=title or "Single Result View")

    # If not exactly 2 columns, fallback to table
    if len(col_meta) != 2:
        return make_table_spec()

    # Detect kinds for both columns
    samples_0 = [r[0] for r in norm_rows]
    samples_1 = [r[1] for r in norm_rows]

    kind_0 = _detect_column_kind(col_meta[0]["name"], col_meta[0]["type"], samples_0)
    kind_1 = _detect_column_kind(col_meta[1]["name"], col_meta[1]["type"], samples_1)

    # Identify date, category, and numeric columns
    date_cols = [i for i, k in enumerate([kind_0, kind_1]) if k == "date"]
    num_cols = [i for i, k in enumerate([kind_0, kind_1]) if k == "number"]
    cat_cols = [i for i, k in enumerate([kind_0, kind_1]) if k == "category"]

    # --------------------------------------------------------------------------
    # RULE 1: One date column plus one number -> LINE
    # --------------------------------------------------------------------------
    if len(date_cols) == 1 and len(num_cols) == 1:
        d_idx = date_cols[0]
        n_idx = num_cols[0]
        x_col = col_names[d_idx]
        y_col = col_names[n_idx]
        chart_title = title or f"{_format_title(y_col)} over {_format_title(x_col)}"

        hints = {}
        if is_money_column(y_col):
            hints[y_col] = "inr_lakh_crore"

        data_dicts = []
        fmt_dicts = []
        for r in norm_rows:
            d = {x_col: r[d_idx], y_col: r[n_idx]}
            fd = dict(d)
            if y_col in hints and r[n_idx] is not None:
                d[f"{y_col}_formatted"] = format_inr(r[n_idx])
                fd[y_col] = format_inr(r[n_idx])
            data_dicts.append(d)
            fmt_dicts.append(fd)

        return ChartSpec(
            kind="line",
            x=x_col,
            y=y_col,
            series=None,
            title=chart_title,
            data=data_dicts,
            rows=norm_rows,
            columns=[x_col, y_col],
            formatted_data=fmt_dicts,
            format_hints=hints,
        )

    # --------------------------------------------------------------------------
    # RULE 3: Two numbers -> SCATTER
    # --------------------------------------------------------------------------
    if len(num_cols) == 2 and len(date_cols) == 0:
        x_col = col_names[0]
        y_col = col_names[1]
        chart_title = title or f"{_format_title(y_col)} vs {_format_title(x_col)}"

        hints = {}
        for c in [x_col, y_col]:
            if is_money_column(c):
                hints[c] = "inr_lakh_crore"

        data_dicts = []
        fmt_dicts = []
        for r in norm_rows:
            d = {x_col: r[0], y_col: r[1]}
            fd = dict(d)
            for c in [x_col, y_col]:
                if c in hints and d[c] is not None:
                    d[f"{c}_formatted"] = format_inr(d[c])
                    fd[c] = format_inr(fd[c])
            data_dicts.append(d)
            fmt_dicts.append(fd)

        return ChartSpec(
            kind="scatter",
            x=x_col,
            y=y_col,
            series=None,
            title=chart_title,
            data=data_dicts,
            rows=norm_rows,
            columns=[x_col, y_col],
            formatted_data=fmt_dicts,
            format_hints=hints,
        )

    # --------------------------------------------------------------------------
    # RULES 2 & 4: One category plus one number -> BAR or PIE
    # --------------------------------------------------------------------------
    if len(cat_cols) == 1 and len(num_cols) == 1:
        c_idx = cat_cols[0]
        n_idx = num_cols[0]
        x_col = col_names[c_idx]
        y_col = col_names[n_idx]

        num_vals = []
        for r in norm_rows:
            try:
                num_vals.append(float(r[n_idx]) if r[n_idx] is not None else 0.0)
            except (ValueError, TypeError):
                num_vals.append(0.0)

        total_sum = sum(num_vals)
        num_categories = len(norm_rows)

        # Check if values represent parts summing to a whole
        # a) explicit flag passed
        # b) values sum to approximately 100 (percentage) or 1.0 (proportion)
        # c) column name suggests share / percentage
        parts_to_whole = False
        if is_part_of_whole is not None:
            parts_to_whole = is_part_of_whole
        elif 98.0 <= total_sum <= 102.0:
            parts_to_whole = True
        elif 0.98 <= total_sum <= 1.02:
            parts_to_whole = True
        elif is_part_of_whole_column(y_col) or is_part_of_whole_column(x_col):
            parts_to_whole = True

        # RULE 4: Parts summing to a whole AND 6 or fewer categories -> PIE
        if parts_to_whole and num_categories <= 6:
            chart_title = title or f"{_format_title(x_col)} Breakdown"
            hints = {}
            if is_money_column(y_col):
                hints[y_col] = "inr_lakh_crore"

            data_dicts = []
            fmt_dicts = []
            for r in norm_rows:
                d = {x_col: r[c_idx], y_col: r[n_idx]}
                fd = dict(d)
                if y_col in hints and r[n_idx] is not None:
                    d[f"{y_col}_formatted"] = format_inr(r[n_idx])
                    fd[y_col] = format_inr(r[n_idx])
                data_dicts.append(d)
                fmt_dicts.append(fd)

            return ChartSpec(
                kind="pie",
                x=x_col,
                y=y_col,
                series=None,
                title=chart_title,
                data=data_dicts,
                rows=norm_rows,
                columns=[x_col, y_col],
                formatted_data=fmt_dicts,
                format_hints=hints,
            )

        # RULE 2: Up to 12 categories -> BAR
        # Cap categories at 12 (grouping the rest as 'Other')
        capped_rows = cap_categories(
            rows=norm_rows,
            cat_idx=c_idx,
            val_idx=n_idx,
            max_categories=cap_max_categories,
            other_label="Other",
        )

        chart_title = title or f"{_format_title(y_col)} by {_format_title(x_col)}"
        hints = {}
        if is_money_column(y_col):
            hints[y_col] = "inr_lakh_crore"

        data_dicts = []
        fmt_dicts = []
        for r in capped_rows:
            d = {x_col: r[c_idx], y_col: r[n_idx]}
            fd = dict(d)
            if y_col in hints and r[n_idx] is not None:
                d[f"{y_col}_formatted"] = format_inr(r[n_idx])
                fd[y_col] = format_inr(r[n_idx])
            data_dicts.append(d)
            fmt_dicts.append(fd)

        return ChartSpec(
            kind="bar",
            x=x_col,
            y=y_col,
            series=None,
            title=chart_title,
            data=data_dicts,
            rows=capped_rows,
            columns=[x_col, y_col],
            formatted_data=fmt_dicts,
            format_hints=hints,
        )

    # --------------------------------------------------------------------------
    # Fallback: TABLE ONLY
    # --------------------------------------------------------------------------
    return make_table_spec()
