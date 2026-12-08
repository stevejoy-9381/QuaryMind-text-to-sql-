"""Semantic schema and metric retriever using FAISS and SentenceTransformers.

Given a user question, retrieves only the relevant tables, columns, semantic metrics,
and join paths without exposing the entire database schema to the LLM.
"""

import os
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("USE_TORCH", "1")

from collections import deque
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Optional, Union

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from app.semantic.loader import (
    load_semantic_layer,
    get_default_paths,
)

# Suppress TensorFlow / oneDNN noisy stdout logs if present
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")


# Primary keys for all 8 Charminar Mart demo tables
TABLE_PRIMARY_KEYS: dict[str, list[str]] = {
    "branches": ["branch_id"],
    "customers": ["customer_id"],
    "categories": ["category_id"],
    "products": ["product_id"],
    "orders": ["order_id"],
    "order_items": ["item_id"],
    "payments": ["payment_id"],
    "returns": ["return_id"],
}

# Foreign key definitions: (from_table, from_col, to_table, to_col, join_condition)
FOREIGN_KEYS: list[dict[str, str]] = [
    {
        "from_table": "orders",
        "from_col": "customer_id",
        "to_table": "customers",
        "to_col": "customer_id",
        "condition": "orders.customer_id = customers.customer_id",
    },
    {
        "from_table": "orders",
        "from_col": "branch_id",
        "to_table": "branches",
        "to_col": "branch_id",
        "condition": "orders.branch_id = branches.branch_id",
    },
    {
        "from_table": "order_items",
        "from_col": "order_id",
        "to_table": "orders",
        "to_col": "order_id",
        "condition": "order_items.order_id = orders.order_id",
    },
    {
        "from_table": "order_items",
        "from_col": "product_id",
        "to_table": "products",
        "to_col": "product_id",
        "condition": "order_items.product_id = products.product_id",
    },
    {
        "from_table": "payments",
        "from_col": "order_id",
        "to_table": "orders",
        "to_col": "order_id",
        "condition": "payments.order_id = orders.order_id",
    },
    {
        "from_table": "returns",
        "from_col": "order_id",
        "to_table": "orders",
        "to_col": "order_id",
        "condition": "returns.order_id = orders.order_id",
    },
    {
        "from_table": "returns",
        "from_col": "item_id",
        "to_table": "order_items",
        "to_col": "item_id",
        "condition": "returns.item_id = order_items.item_id",
    },
    {
        "from_table": "products",
        "from_col": "category_id",
        "to_table": "categories",
        "to_col": "category_id",
        "condition": "products.category_id = categories.category_id",
    },
    {
        "from_table": "categories",
        "from_col": "parent_category_id",
        "to_table": "categories",
        "to_col": "category_id",
        "condition": "categories.parent_category_id = categories.category_id",
    },
]

# Map table -> list of foreign key column names
TABLE_FOREIGN_KEYS: dict[str, list[str]] = {}
for fk in FOREIGN_KEYS:
    TABLE_FOREIGN_KEYS.setdefault(fk["from_table"], []).append(fk["from_col"])
for tbl in TABLE_PRIMARY_KEYS:
    TABLE_FOREIGN_KEYS.setdefault(tbl, [])


@dataclass
class RetrievedColumn:
    """Metadata describing a selected table column."""
    name: str
    description: str
    sample_values: list[Any] = field(default_factory=list)
    synonyms: list[str] = field(default_factory=list)
    is_primary_key: bool = False
    is_foreign_key: bool = False


@dataclass
class RetrievedContext:
    """Aggregated semantic context extracted for a specific natural language query."""
    question: str
    tables: list[str]
    columns: dict[str, list[dict[str, Any]]]
    metrics: list[dict[str, Any]]
    join_paths: list[str]

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)

    def format_for_prompt(self) -> str:
        """Render a concise markdown context snippet for LLM prompts."""
        lines: list[str] = [f"### Relevant Tables ({', '.join(self.tables)})"]
        for tbl in self.tables:
            lines.append(f"\n#### Table: `{tbl}`")
            cols = self.columns.get(tbl, [])
            for c in cols:
                pk_flag = " [PK]" if c.get("is_primary_key") else ""
                fk_flag = " [FK]" if c.get("is_foreign_key") else ""
                lines.append(f"- `{c['name']}`{pk_flag}{fk_flag}: {c['description']}")

        if self.metrics:
            lines.append("\n### Matching Semantic Metrics")
            for m in self.metrics:
                lines.append(f"- **{m['name']}**: {m['description']} (SQL: `{m['sql_expression']}`)")

        if self.join_paths:
            lines.append("\n### Join Paths")
            for j in self.join_paths:
                lines.append(f"- `{j}`")

        return "\n".join(lines)


class SemanticRetriever:
    """FAISS-backed semantic retriever over schema glossary columns and metric definitions."""

    MODEL_NAME = "all-MiniLM-L6-v2"

    def __init__(
        self,
        cache_dir: Optional[str] = None,
        model_name: str = MODEL_NAME,
    ) -> None:
        """Initialize SemanticRetriever with disk cache and SentenceTransformer model."""
        self.model_name = model_name
        base_dir = Path(__file__).resolve().parent
        self.cache_dir = Path(cache_dir) if cache_dir else base_dir / "faiss_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.index_path = self.cache_dir / "faiss_index.bin"
        self.meta_path = self.cache_dir / "faiss_meta.json"

        self._model: Optional[SentenceTransformer] = None
        self._index: Optional[faiss.Index] = None
        self._documents: list[dict[str, Any]] = []

        self.metrics_path, self.glossary_path = get_default_paths()
        self.metrics_cfg, self.glossary_cfg = load_semantic_layer()

        self._ensure_index()

    def _get_model(self) -> SentenceTransformer:
        """Lazily initialize the sentence-transformer encoder."""
        if self._model is None:
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def _compute_yaml_hash(self) -> str:
        """Compute combined SHA-256 hash of metrics.yaml and glossary.yaml."""
        hasher = hashlib.sha256()
        with open(self.metrics_path, "rb") as f:
            hasher.update(f.read())
        with open(self.glossary_path, "rb") as f:
            hasher.update(f.read())
        return hasher.hexdigest()

    def _build_documents(self) -> tuple[list[str], list[dict[str, Any]]]:
        """Construct semantic documents for every glossary column and defined metric."""
        texts: list[str] = []
        metadata: list[dict[str, Any]] = []

        # 1. Column documents: 'table.column: description. synonyms: ...'
        for table_name, table_model in self.glossary_cfg.tables.items():
            for col_name, col_meta in table_model.columns.items():
                syns = ", ".join(col_meta.synonyms) if col_meta.synonyms else "none"
                doc_text = f"{table_name}.{col_name}: {col_meta.description}. synonyms: {syns}"
                texts.append(doc_text)
                metadata.append({
                    "type": "column",
                    "table": table_name,
                    "column": col_name,
                    "description": col_meta.description,
                    "sample_values": col_meta.sample_values,
                    "synonyms": col_meta.synonyms,
                    "text": doc_text,
                })

        # 2. Metric documents: 'metric: name. description: ... synonyms: ... sql: ...'
        for metric in self.metrics_cfg.metrics:
            syns = ", ".join(metric.synonyms) if metric.synonyms else "none"
            joins = ", ".join(metric.required_joins) if metric.required_joins else "none"
            doc_text = (
                f"metric: {metric.name}. description: {metric.description}. "
                f"synonyms: {syns}. sql: {metric.sql_expression}. required_joins: {joins}"
            )
            texts.append(doc_text)
            metadata.append({
                "type": "metric",
                "name": metric.name,
                "description": metric.description,
                "sql_expression": metric.sql_expression,
                "required_joins": metric.required_joins,
                "default_filters": metric.default_filters,
                "synonyms": metric.synonyms,
                "text": doc_text,
            })

        return texts, metadata

    def _ensure_index(self) -> None:
        """Load FAISS index from disk or rebuild if YAML hashes differ."""
        current_hash = self._compute_yaml_hash()

        # Check if saved index exists and matches current YAML hash
        if self.index_path.exists() and self.meta_path.exists():
            try:
                with open(self.meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                if meta.get("hash") == current_hash and "documents" in meta:
                    self._index = faiss.read_index(str(self.index_path))
                    self._documents = meta["documents"]
                    return
            except Exception:
                # Corrupted or unreadable index -> rebuild
                pass

        # Rebuild index
        texts, metadata = self._build_documents()
        model = self._get_model()
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(np.ascontiguousarray(embeddings.astype("float32")))

        faiss.write_index(index, str(self.index_path))
        with open(self.meta_path, "w", encoding="utf-8") as f:
            json.dump({"hash": current_hash, "documents": metadata}, f, indent=2)

        self._index = index
        self._documents = metadata

    def _find_bridge_path(
        self,
        start_table: str,
        end_table: str,
        allowed_tables: Optional[set[str]] = None,
    ) -> list[str]:
        """Breadth-first search finding shortest path of intermediate tables between two tables."""
        if start_table == end_table:
            return [start_table]

        adj: dict[str, list[str]] = {}
        for edge in FOREIGN_KEYS:
            t1, t2 = edge["from_table"], edge["to_table"]
            # WHY: Only traverse edges connecting tables permitted for the current user's role
            if allowed_tables is not None and (t1 not in allowed_tables or t2 not in allowed_tables):
                continue
            adj.setdefault(t1, []).append(t2)
            adj.setdefault(t2, []).append(t1)

        queue: deque[list[str]] = deque([[start_table]])
        visited: set[str] = {start_table}

        while queue:
            path = queue.popleft()
            node = path[-1]
            if node == end_table:
                return path

            for neighbor in adj.get(node, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])

        return []

    def _connect_tables(
        self,
        seed_tables: set[str],
        allowed_tables: Optional[set[str]] = None,
    ) -> set[str]:
        """Ensure all seed tables form a connected subgraph by adding intermediate bridge tables."""
        if len(seed_tables) <= 1:
            return set(seed_tables)

        connected_tables = set(seed_tables)
        tables_list = list(seed_tables)

        for i in range(len(tables_list)):
            for j in range(i + 1, len(tables_list)):
                t1, t2 = tables_list[i], tables_list[j]
                path = self._find_bridge_path(t1, t2, allowed_tables=allowed_tables)
                for node in path:
                    connected_tables.add(node)

        return connected_tables

    def _extract_join_paths(self, tables: set[str]) -> list[str]:
        """Derive active SQL join conditions between the selected tables from foreign key graph."""
        active_conditions: list[str] = []
        for edge in FOREIGN_KEYS:
            if edge["from_table"] in tables and edge["to_table"] in tables:
                # If orders is not in tables, returns.item_id = order_items.item_id is used.
                # If both returns and orders are in tables but not order_items, returns.order_id = orders.order_id is used.
                # Avoid redundant cycles: if returns, order_items, and orders are all present, order_items connects orders.
                if edge["condition"] not in active_conditions:
                    active_conditions.append(edge["condition"])
        return active_conditions

    def retrieve(
        self,
        question: str,
        top_k_columns: int = 12,
        user: Optional[Any] = None,
        allowed_tables: Optional[Union[set[str], list[str]]] = None,
        allowed_columns: Optional[Union[dict[str, Any], set[str], list[str]]] = None,
    ) -> RetrievedContext:
        """Retrieve minimal relevant tables, columns, metrics, and join paths for a question.
        
        Args:
            question: Natural language analytics query.
            top_k_columns: Maximum number of raw semantic column matches to retrieve.
            user: Optional user model or role to evaluate allowed schema permissions.
            allowed_tables: Optional whitelist of permitted tables.
            allowed_columns: Optional whitelist of permitted columns.

        Returns:
            RetrievedContext populated with permitted tables, columns, metrics, and join paths.
        """
        # Resolve user permissions if provided and explicit whitelists are not supplied
        if user is not None and allowed_tables is None and allowed_columns is None:
            from app.security.access import get_allowed_schema
            schema = get_allowed_schema(user)
            allowed_tables = schema.allowed_tables
            allowed_columns = schema.allowed_columns

        # Normalize allowed_tables to lowercase set
        allowed_tables_set: Optional[set[str]] = None
        if allowed_tables is not None:
            allowed_tables_set = {t.lower().strip('"') for t in allowed_tables}

        # Normalize allowed_columns to table -> set of lowercase columns
        allowed_columns_dict: Optional[dict[str, set[str]]] = None
        if allowed_columns is not None:
            if isinstance(allowed_columns, dict):
                allowed_columns_dict = {}
                for t, cols in allowed_columns.items():
                    c_set: set[str] = set()
                    for c in cols:
                        if isinstance(c, dict) and "name" in c:
                            c_set.add(str(c["name"]).lower().strip('"'))
                        else:
                            c_set.add(str(c).lower().strip('"'))
                    allowed_columns_dict[t.lower().strip('"')] = c_set
            elif isinstance(allowed_columns, (set, list)):
                flat_set = {str(c).lower().strip('"') for c in allowed_columns}
                allowed_columns_dict = {}
                tbl_universe = allowed_tables_set or set(TABLE_PRIMARY_KEYS.keys())
                for t in tbl_universe:
                    allowed_columns_dict[t] = flat_set

        model = self._get_model()
        q_emb = model.encode([question], normalize_embeddings=True, show_progress_bar=False)

        distances, indices = self._index.search(q_emb.astype("float32"), min(top_k_columns, len(self._documents)))

        matched_columns_by_table: dict[str, set[str]] = {}
        matched_metrics: list[dict[str, Any]] = []
        seed_tables: set[str] = set()

        q_lower = question.lower()

        # 1. Exact metric matching via word boundary
        for m in self.metrics_cfg.metrics:
            pattern = r"\b" + re.escape(m.name.lower()) + r"\b"
            syn_matches = [
                s for s in m.synonyms
                if re.search(r"\b" + re.escape(s.lower()) + r"\b", q_lower)
            ]
            if re.search(pattern, q_lower) or syn_matches:
                metric_tables: set[str] = set()
                if m.name in ["revenue", "net_revenue", "aov"]:
                    metric_tables.update(["payments", "orders"])
                elif m.name in ["return_rate"]:
                    metric_tables.update(["returns", "order_items"])
                elif m.name in ["cancellation_rate", "active_customer"]:
                    metric_tables.update(["orders"])
                if m.required_joins:
                    for rj in m.required_joins:
                        join_match = re.search(r"\bjoin\s+([a-z_][a-z0-9_]*)", rj, re.IGNORECASE)
                        if join_match:
                            metric_tables.add(join_match.group(1).lower())
                        elif re.fullmatch(r"[a-z_][a-z0-9_]*", rj.strip(), re.IGNORECASE):
                            metric_tables.add(rj.strip().lower())

                # WHY: Filter out metrics whose required underlying tables are forbidden to the role
                if allowed_tables_set is not None and not metric_tables.issubset(allowed_tables_set):
                    continue

                if not any(item["name"] == m.name for item in matched_metrics):
                    matched_metrics.append(m.model_dump())
                    seed_tables.update(metric_tables)

        # 2. Key entity / domain keyword detection
        has_revenue = "revenue" in q_lower or "sales" in q_lower or "turnover" in q_lower
        has_city = "city" in q_lower or "metro" in q_lower or "location" in q_lower
        has_customer = "customer" in q_lower or "client" in q_lower or "shopper" in q_lower
        has_branch = "branch" in q_lower or "store" in q_lower or "outlet" in q_lower
        has_return = "return" in q_lower or "refund" in q_lower or "returned" in q_lower
        has_product = "product" in q_lower or "item" in q_lower or "sku" in q_lower or "brand" in q_lower
        has_order = "order" in q_lower and not has_product and not has_return
        has_payment = "payment" in q_lower or "paid" in q_lower or "method" in q_lower
        has_category = "category" in q_lower or "dept" in q_lower

        if has_revenue and (allowed_tables_set is None or "payments" in allowed_tables_set):
            seed_tables.add("payments")
            seed_tables.add("orders")

        # 'revenue by city': in retail store performance, city maps to branch location
        if has_city:
            if has_customer and not has_revenue and (allowed_tables_set is None or "customers" in allowed_tables_set):
                seed_tables.add("customers")
            elif allowed_tables_set is None or "branches" in allowed_tables_set:
                seed_tables.add("branches")

        if has_branch and (allowed_tables_set is None or "branches" in allowed_tables_set):
            seed_tables.add("branches")

        if has_customer and (allowed_tables_set is None or "customers" in allowed_tables_set):
            seed_tables.add("customers")

        if has_return and (allowed_tables_set is None or "returns" in allowed_tables_set):
            seed_tables.add("returns")

        if has_product and (allowed_tables_set is None or "products" in allowed_tables_set):
            seed_tables.add("products")

        if has_category and (allowed_tables_set is None or "categories" in allowed_tables_set):
            seed_tables.add("categories")

        if has_payment and (allowed_tables_set is None or "payments" in allowed_tables_set):
            seed_tables.add("payments")

        if has_order and (allowed_tables_set is None or "orders" in allowed_tables_set):
            seed_tables.add("orders")

        # 3. Process vector similarity search results
        for score, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(self._documents):
                continue
            doc = self._documents[idx]

            if doc["type"] == "metric":
                metric_tables = set()
                if doc["name"] in ["revenue", "net_revenue", "aov"]:
                    metric_tables.update(["payments", "orders"])
                elif doc["name"] in ["return_rate"]:
                    metric_tables.update(["returns", "order_items"])
                if allowed_tables_set is not None and not metric_tables.issubset(allowed_tables_set):
                    continue

                if score >= 0.35 or doc["name"].lower() in q_lower:
                    if not any(item["name"] == doc["name"] for item in matched_metrics):
                        matched_metrics.append(doc)
                        seed_tables.update(metric_tables)

            elif doc["type"] == "column":
                table = doc["table"]
                col = doc["column"]

                # Enforce RBAC filtering on columns and tables
                if allowed_tables_set is not None and table not in allowed_tables_set:
                    continue
                if allowed_columns_dict is not None and table in allowed_columns_dict:
                    if col not in allowed_columns_dict[table]:
                        continue

                # Only include column if score is high or table is already relevant
                if score >= 0.38 or table in seed_tables:
                    if not seed_tables or table in seed_tables or score >= 0.42:
                        matched_columns_by_table.setdefault(table, set()).add(col)
                        if not seed_tables:
                            seed_tables.add(table)

        # 4. Connect seed tables using foreign key graph (within allowed tables boundary)
        final_tables = self._connect_tables(seed_tables, allowed_tables=allowed_tables_set)
        if allowed_tables_set is not None:
            final_tables = final_tables.intersection(allowed_tables_set)

        # 5. Include primary and foreign keys of every selected table (filtered by allowed columns)
        final_columns: dict[str, list[dict[str, Any]]] = {}
        for tbl in sorted(final_tables):
            if allowed_tables_set is not None and tbl not in allowed_tables_set:
                continue
            table_glossary = self.glossary_cfg.tables.get(tbl)
            pks = set(TABLE_PRIMARY_KEYS.get(tbl, []))
            fks = set(TABLE_FOREIGN_KEYS.get(tbl, []))
            matched_cols = matched_columns_by_table.get(tbl, set())

            candidate_cols = pks.union(fks).union(matched_cols)
            # Filter candidate columns strictly against role whitelist
            if allowed_columns_dict is not None and tbl in allowed_columns_dict:
                candidate_cols = candidate_cols.intersection(allowed_columns_dict[tbl])

            cols_for_table: list[dict[str, Any]] = []
            if table_glossary:
                for col_name in table_glossary.columns:
                    if col_name in candidate_cols:
                        c_meta = table_glossary.columns[col_name]
                        cols_for_table.append({
                            "name": col_name,
                            "description": c_meta.description,
                            "sample_values": c_meta.sample_values,
                            "synonyms": c_meta.synonyms,
                            "is_primary_key": col_name in pks,
                            "is_foreign_key": col_name in fks,
                        })

            final_columns[tbl] = cols_for_table

        # 6. Derive join paths between all final tables
        join_paths = self._extract_join_paths(final_tables)

        return RetrievedContext(
            question=question,
            tables=sorted(list(final_tables)),
            columns=final_columns,
            metrics=matched_metrics,
            join_paths=join_paths,
        )


# Global singleton instance for easy module-level retrieval
_RETRIEVER_INSTANCE: Optional[SemanticRetriever] = None


def get_retriever() -> SemanticRetriever:
    """Retrieve or initialize the global SemanticRetriever singleton."""
    global _RETRIEVER_INSTANCE
    if _RETRIEVER_INSTANCE is None:
        _RETRIEVER_INSTANCE = SemanticRetriever()
    return _RETRIEVER_INSTANCE


def retrieve(
    question: str,
    top_k_columns: int = 12,
    user: Optional[Any] = None,
    allowed_tables: Optional[Union[set[str], list[str]]] = None,
    allowed_columns: Optional[Union[dict[str, Any], set[str], list[str]]] = None,
) -> RetrievedContext:
    """Convenience module function executing semantic retrieval for a question with RBAC filtering."""
    retriever = get_retriever()
    return retriever.retrieve(
        question,
        top_k_columns=top_k_columns,
        user=user,
        allowed_tables=allowed_tables,
        allowed_columns=allowed_columns,
    )
