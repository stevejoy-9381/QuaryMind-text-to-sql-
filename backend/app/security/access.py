"""Role-based access control (RBAC) schema filter and permission evaluator.

Enforces table and column level authorization in code, completely independent
of LLM prompts. Restricts retriever indexing, SQL validation, and orchestrator execution.
"""

from dataclasses import dataclass
import re
from typing import Any, Optional, Union
from sqlalchemy.orm import Session

from app.db.models import Role, RolePermission, User
from app.db.session import SessionLocal

# Canonical schema definitions for Charminar Mart demo tables
TABLE_SCHEMAS: dict[str, list[str]] = {
    "branches": ["branch_id", "name", "city", "region", "opened_on", "manager_name"],
    "customers": ["customer_id", "full_name", "email", "phone", "city", "signup_date", "segment"],
    "categories": ["category_id", "name", "parent_category_id"],
    "products": ["product_id", "sku", "name", "category_id", "brand", "unit_price", "cost_price", "is_active"],
    "orders": ["order_id", "customer_id", "branch_id", "order_ts", "status", "channel", "discount_amt"],
    "order_items": ["item_id", "order_id", "product_id", "qty", "unit_price_at_sale"],
    "payments": ["payment_id", "order_id", "method", "amt", "paid_ts", "status"],
    "returns": ["return_id", "order_id", "item_id", "reason", "returned_on", "refund_amt"],
}

ROLE_ID_MAP: dict[int, str] = {
    1: "admin",
    2: "analyst",
    3: "viewer",
}

ROLE_NAME_MAP: dict[str, int] = {
    "admin": 1,
    "analyst": 2,
    "viewer": 3,
}


@dataclass
class AllowedSchema:
    """Container for permitted database tables and column whitelists.
    
    Attributes:
        allowed_tables: Set of permitted table names.
        allowed_columns: Dictionary mapping each allowed table to its allowed column names.
        role_name: Normalized role identifier string.
    """
    allowed_tables: set[str]
    allowed_columns: dict[str, list[str]]
    role_name: str

    def __iter__(self):
        """Enable tuple unpacking: allowed_tables, allowed_columns = get_allowed_schema(user)."""
        return iter((self.allowed_tables, self.allowed_columns))


def _resolve_role_info(user: Any) -> tuple[str, Optional[int]]:
    """Extract normalized role name and optional role ID from various user representations."""
    if user is None:
        # WHY: Default to least-privileged role (viewer) when user identity is unprovided
        return "viewer", 3

    if isinstance(user, str):
        role_str = user.lower().strip()
        role_id = ROLE_NAME_MAP.get(role_str)
        return role_str, role_id

    if isinstance(user, dict):
        if "role" in user:
            r = user["role"]
            if isinstance(r, str):
                return r.lower().strip(), ROLE_NAME_MAP.get(r.lower().strip())
            elif isinstance(r, dict) and "name" in r:
                r_name = str(r["name"]).lower().strip()
                return r_name, ROLE_NAME_MAP.get(r_name)
        if "role_id" in user:
            r_id = int(user["role_id"])
            return ROLE_ID_MAP.get(r_id, "viewer"), r_id

    if isinstance(user, User):
        if user.role and hasattr(user.role, "name"):
            r_name = user.role.name.lower().strip()
            return r_name, user.role_id
        if user.role_id:
            return ROLE_ID_MAP.get(user.role_id, "viewer"), user.role_id

    if hasattr(user, "role"):
        attr_role = getattr(user, "role")
        if isinstance(attr_role, str):
            return attr_role.lower().strip(), getattr(user, "role_id", None)
        if hasattr(attr_role, "name"):
            return str(attr_role.name).lower().strip(), getattr(user, "role_id", None)

    if hasattr(user, "role_id"):
        r_id = getattr(user, "role_id")
        if isinstance(r_id, int):
            return ROLE_ID_MAP.get(r_id, "viewer"), r_id

    return "viewer", 3


def _get_default_schema_for_role(role_name: str) -> AllowedSchema:
    """Construct canonical default schema permissions for admin, analyst, or viewer."""
    if role_name == "admin":
        allowed_tables = set(TABLE_SCHEMAS.keys())
        allowed_cols = {tbl: list(cols) for tbl, cols in TABLE_SCHEMAS.items()}
        return AllowedSchema(allowed_tables=allowed_tables, allowed_columns=allowed_cols, role_name=role_name)

    if role_name == "analyst":
        allowed_tables = set(TABLE_SCHEMAS.keys())
        allowed_cols = {}
        for tbl, cols in TABLE_SCHEMAS.items():
            if tbl == "customers":
                # WHY: Analysts must not access PII fields (email and phone)
                allowed_cols[tbl] = [c for c in cols if c not in ("email", "phone")]
            else:
                allowed_cols[tbl] = list(cols)
        return AllowedSchema(allowed_tables=allowed_tables, allowed_columns=allowed_cols, role_name=role_name)

    # Default to viewer: branches, products, categories, orders, order_items and no customer columns
    viewer_tables = {"branches", "products", "categories", "orders", "order_items"}
    viewer_cols = {tbl: list(TABLE_SCHEMAS[tbl]) for tbl in viewer_tables}
    return AllowedSchema(allowed_tables=viewer_tables, allowed_columns=viewer_cols, role_name="viewer")


def get_allowed_schema(user: Any, db: Optional[Session] = None) -> AllowedSchema:
    """Return permitted tables and allowed columns for the given user's role."""
    role_name, role_id = _resolve_role_info(user)

    # 1. Attempt database lookup if session is provided or accessible
    session_to_close: Optional[Session] = None
    active_session = db
    if active_session is None:
        try:
            session_to_close = SessionLocal()
            active_session = session_to_close
        except Exception:
            active_session = None

    if active_session is not None:
        try:
            # Query role permissions by role_id or role name
            query = active_session.query(RolePermission)
            if role_id is not None:
                query = query.filter(RolePermission.role_id == role_id)
            else:
                query = query.join(Role).filter(Role.name == role_name)

            db_perms = query.all()
            if db_perms:
                allowed_tables: set[str] = set()
                allowed_cols: dict[str, list[str]] = {}
                for perm in db_perms:
                    tbl = perm.table_name.lower().strip()
                    allowed_tables.add(tbl)
                    cols = perm.allowed_columns if isinstance(perm.allowed_columns, list) else []
                    allowed_cols[tbl] = [str(c).lower().strip() for c in cols]
                return AllowedSchema(
                    allowed_tables=allowed_tables,
                    allowed_columns=allowed_cols,
                    role_name=role_name,
                )
        except Exception:
            # Fall back to hardcoded default rules on database errors
            pass
        finally:
            if session_to_close is not None:
                session_to_close.close()

    # 2. Fall back to canonical defaults
    return _get_default_schema_for_role(role_name)


def get_restricted_fields(user: Any) -> list[str]:
    """List explicitly forbidden columns and tables for the given user's role."""
    role_name, _ = _resolve_role_info(user)
    if role_name == "admin":
        return []
    if role_name == "analyst":
        return ["customers.email", "customers.phone"]
    # Viewer restricted fields
    return [
        "customers.email",
        "customers.phone",
        "customers.full_name",
        "customers.signup_date",
        "customers.segment",
        "customers.city",
        "customers",
        "payments",
        "returns",
    ]


def build_role_refusal_message(role: str, restricted_field: str) -> str:
    """Generate user-facing refusal explaining role restriction and offering an allowed alternative."""
    field_lower = restricted_field.lower().strip()
    norm_role = role.lower().strip()

    if "email" in field_lower:
        alt = "As an allowed alternative, you can query customer_id, full_name, city, or segment."
    elif "phone" in field_lower:
        alt = "As an allowed alternative, you can query customer_id, full_name, city, or segment."
    elif "customer" in field_lower:
        alt = "As an allowed alternative, you can query store metrics across branches, products, categories, orders, or order_items."
    elif "payment" in field_lower or "amt" in field_lower:
        alt = "As an allowed alternative, you can query order amounts and product sales from orders or order_items."
    elif "return" in field_lower:
        alt = "As an allowed alternative, you can query order fulfillment statuses from orders."
    else:
        alt = "As an allowed alternative, you can query allowed retail tables (branches, products, categories, orders, order_items)."

    # WHY: Explicitly name the restricted field and user role so the user clearly understands the boundary
    return f"Your role ('{norm_role}') cannot access the restricted field '{restricted_field}'. {alt}"


def check_forbidden_request(question: str, user: Any) -> Optional[tuple[str, str]]:
    """Detect if a user question explicitly asks for data forbidden to their role."""
    role_name, _ = _resolve_role_info(user)
    if role_name == "admin":
        return None

    q_lower = question.lower()

    # 1. Check for email access (forbidden to analyst and viewer)
    if re.search(r"\b(email|emails|email_address|contact_email)\b", q_lower):
        msg = build_role_refusal_message(role_name, "customers.email")
        return "customers.email", msg

    # 2. Check for phone access (forbidden to analyst and viewer)
    if re.search(r"\b(phone|mobile|phone_number|contact_number)\b", q_lower):
        msg = build_role_refusal_message(role_name, "customers.phone")
        return "customers.phone", msg

    # 3. Check for viewer-specific restrictions (customers, payments, returns)
    if role_name == "viewer":
        if re.search(r"\b(customer|customers|shopper|shoppers|buyer|client)\b", q_lower):
            # Check if asking for customer attributes (names, profiles, customer list)
            if any(term in q_lower for term in ("who", "name", "address", "profile", "list", "show", "detail", "segment", "signup")):
                msg = build_role_refusal_message("viewer", "customers")
                return "customers", msg

        if re.search(r"\b(payment|payments|payment_id|paid_ts|refund_amt)\b", q_lower):
            msg = build_role_refusal_message("viewer", "payments")
            return "payments", msg

        if re.search(r"\b(return|returns|return_id|refunds|returned_on)\b", q_lower):
            msg = build_role_refusal_message("viewer", "returns")
            return "returns", msg

    return None
