"""Clarifier module for disambiguating vague analytics questions with metric-backed options.

When a question contains ambiguous superlatives or evaluative terms without a specified metric
(e.g., "who is the best customer?", "which is the best branch?"), this module builds structured
clarifications offering 2 to 4 options backed strictly by metrics in metrics.yaml.

Also manages persisting paused runs into the app database with a 10-minute expiry.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import os
import re
from typing import Any, Optional
import uuid

import psycopg
from psycopg.rows import dict_row

from app.agent.llm import LLMProvider, GroqProvider
from app.semantic.loader import load_semantic_layer


@dataclass
class Clarification:
    """Structured clarification payload for user disambiguation."""
    prompt_text: str
    options: list[str]
    default_option: str
    metric_keys: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "prompt_text": self.prompt_text,
            "options": self.options,
            "default_option": self.default_option,
            "metric_keys": self.metric_keys,
        }


# Canonical metric option mappings derived strictly from metrics.yaml
METRIC_OPTIONS_MAP: dict[str, dict[str, str]] = {
    "revenue": {
        "name": "revenue",
        "customer_label": "By total revenue (gross spend)",
        "branch_label": "By total revenue (gross sales)",
        "product_label": "By total revenue generated",
        "general_label": "By total revenue",
    },
    "net_revenue": {
        "name": "net_revenue",
        "customer_label": "By net revenue (spend minus returns)",
        "branch_label": "By net revenue (sales minus returns)",
        "product_label": "By net revenue (after returns)",
        "general_label": "By net revenue",
    },
    "aov": {
        "name": "aov",
        "customer_label": "By average order value (AOV)",
        "branch_label": "By average order value (AOV)",
        "product_label": "By average basket value",
        "general_label": "By average order value (AOV)",
    },
    "return_rate": {
        "name": "return_rate",
        "customer_label": "By lowest return rate",
        "branch_label": "By lowest return rate",
        "product_label": "By lowest product return rate",
        "general_label": "By return rate",
    },
    "cancellation_rate": {
        "name": "cancellation_rate",
        "customer_label": "By lowest cancellation rate",
        "branch_label": "By lowest order cancellation rate",
        "product_label": "By cancellation rate",
        "general_label": "By cancellation rate",
    },
    "active_customer": {
        "name": "active_customer",
        "customer_label": "By recency (active in last 90 days)",
        "branch_label": "By active customer volume",
        "product_label": "By unique active buyers",
        "general_label": "By active customer count",
    },
}


def get_verified_metrics() -> list[str]:
    """Load and return valid metric names from metrics.yaml."""
    try:
        metrics_cfg, _ = load_semantic_layer()
        return [m.name for m in metrics_cfg.metrics]
    except Exception:
        return list(METRIC_OPTIONS_MAP.keys())


def build_clarification(
    question: str,
    context: Optional[Any] = None,
    provider: Optional[LLMProvider] = None,
) -> Clarification:
    """Build a structured Clarification with 2 to 4 options backed strictly by metrics.yaml.
    
    Args:
        question: The ambiguous query string.
        context: Optional semantic or schema context.
        provider: Optional LLM provider instance.

    Returns:
        Clarification with prompt_text, 2-4 options, and default_option.
    """
    valid_metrics = get_verified_metrics()
    q_lower = question.lower()

    # Detect entity focus
    is_customer = any(w in q_lower for w in ["customer", "shopper", "client", "buyer"])
    is_branch = any(w in q_lower for w in ["branch", "store", "outlet", "location", "manager"])
    is_product = any(w in q_lower for w in ["product", "item", "sku", "category", "brand"])

    if is_customer:
        prompt_text = "To find the 'best customer', how would you like to measure them?"
        chosen_metric_keys = ["revenue", "net_revenue", "aov", "return_rate"]
        options = [
            METRIC_OPTIONS_MAP[m]["customer_label"]
            for m in chosen_metric_keys
            if m in valid_metrics
        ]
    elif is_branch:
        prompt_text = "To evaluate the 'best branch', which performance metric would you like to use?"
        chosen_metric_keys = ["revenue", "net_revenue", "aov", "cancellation_rate"]
        options = [
            METRIC_OPTIONS_MAP[m]["branch_label"]
            for m in chosen_metric_keys
            if m in valid_metrics
        ]
    elif is_product:
        prompt_text = "To rank 'top products', which metric should we sort by?"
        chosen_metric_keys = ["revenue", "net_revenue", "return_rate"]
        options = [
            METRIC_OPTIONS_MAP[m]["product_label"]
            for m in chosen_metric_keys
            if m in valid_metrics
        ]
    else:
        prompt_text = "Your question can be measured using different business metrics. How would you like to calculate this?"
        chosen_metric_keys = ["revenue", "net_revenue", "aov"]
        options = [
            METRIC_OPTIONS_MAP[m]["general_label"]
            for m in chosen_metric_keys
            if m in valid_metrics
        ]

    # Enforce constraint: between 2 and 4 options
    options = options[:4]
    if len(options) < 2:
        options = ["By total revenue", "By net revenue"]
        chosen_metric_keys = ["revenue", "net_revenue"]

    default_option = options[0]

    return Clarification(
        prompt_text=prompt_text,
        options=options,
        default_option=default_option,
        metric_keys=chosen_metric_keys[:len(options)],
    )


# ==============================================================================
# Paused Run Database Storage with 10-Minute Expiry
# ==============================================================================

def get_app_db_connection_url(override_url: Optional[str] = None) -> str:
    """Retrieve normalized PostgreSQL connection URL for app database."""
    url = override_url or os.getenv("DATABASE_URL_APP", "")
    if not url:
        url = "postgresql://postgres:steve%40123joy@localhost:5433/querymind_app"

    if url.startswith("postgresql+psycopg://"):
        url = "postgresql://" + url[len("postgresql+psycopg://"):]
    elif url.startswith("postgresql+asyncpg://"):
        url = "postgresql://" + url[len("postgresql+asyncpg://"):]

    return url


def init_paused_runs_table(conn_url: Optional[str] = None) -> None:
    """Ensure the paused_runs table exists in querymind_app database."""
    db_url = get_app_db_connection_url(conn_url)
    create_sql = """
    CREATE TABLE IF NOT EXISTS paused_runs (
        run_id VARCHAR(64) PRIMARY KEY,
        question TEXT NOT NULL,
        clarification JSONB NOT NULL,
        state_data JSONB NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_paused_runs_expires_at ON paused_runs(expires_at);
    """
    try:
        with psycopg.connect(db_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(create_sql)
    except Exception as exc:
        # Fallback for offline or test environments
        pass


def save_paused_run(
    run_id: str,
    question: str,
    clarification: Clarification,
    state_data: dict[str, Any],
    ttl_seconds: int = 600,
    conn_url: Optional[str] = None,
) -> None:
    """Store paused agent run in app database with 10-minute expiry (600s default)."""
    init_paused_runs_table(conn_url)
    db_url = get_app_db_connection_url(conn_url)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)

    insert_sql = """
    INSERT INTO paused_runs (run_id, question, clarification, state_data, expires_at)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (run_id) DO UPDATE SET
        question = EXCLUDED.question,
        clarification = EXCLUDED.clarification,
        state_data = EXCLUDED.state_data,
        expires_at = EXCLUDED.expires_at;
    """
    with psycopg.connect(db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                insert_sql,
                (
                    run_id,
                    question,
                    json.dumps(clarification.to_dict()),
                    json.dumps(state_data),
                    expires_at,
                ),
            )


def get_paused_run(run_id: str, conn_url: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Retrieve active paused run from database, returning None if expired or not found."""
    init_paused_runs_table(conn_url)
    db_url = get_app_db_connection_url(conn_url)
    query_sql = """
    SELECT run_id, question, clarification, state_data, expires_at
    FROM paused_runs
    WHERE run_id = %s;
    """
    with psycopg.connect(db_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(query_sql, (run_id,))
            row = cur.fetchone()
            if not row:
                return None

            expires_at = row["expires_at"]
            # Convert to UTC comparison
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)

            now_utc = datetime.now(timezone.utc)
            if expires_at <= now_utc:
                # Expired: clean up record and return None
                delete_paused_run(run_id, conn_url)
                return None

            return dict(row)


def delete_paused_run(run_id: str, conn_url: Optional[str] = None) -> None:
    """Remove paused run from database once resumed or expired."""
    db_url = get_app_db_connection_url(conn_url)
    delete_sql = "DELETE FROM paused_runs WHERE run_id = %s;"
    try:
        with psycopg.connect(db_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(delete_sql, (run_id,))
    except Exception:
        pass
