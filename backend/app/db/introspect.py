"""Database schema introspection, host safety validation, and draft glossary generation.

Enforces:
1. Rejection of hosts that resolve to private or loopback ranges (unless authorized demo DB).
2. 5-second connect timeout for remote database operations.
3. Verification of strictly read-only credentials (rejection of superusers, database CREATE,
   schema CREATE, and INSERT/UPDATE/DELETE/TRUNCATE privileges).
4. Automated extraction of tables, columns, primary keys, foreign keys, and empty draft glossary.
"""

from datetime import datetime, timezone
import ipaddress
import os
import re
import socket
from typing import Any, Optional
import urllib.parse

import psycopg

# Authorized hostnames/service names for the internal demo database
AUTHORIZED_DEMO_HOSTS = {
    "postgres",
    "demo-db",
    "retail_demo",
    "localhost",
    "127.0.0.1",
}


def parse_connection_url(url: str) -> dict[str, Any]:
    """Parse a PostgreSQL connection URL into component parts."""
    # Normalize dialect prefix if present
    normalized_url = url
    if normalized_url.startswith("postgresql+psycopg://"):
        normalized_url = "postgresql://" + normalized_url[len("postgresql+psycopg://") :]
    elif normalized_url.startswith("postgres://"):
        normalized_url = "postgresql://" + normalized_url[len("postgres://") :]

    parsed = urllib.parse.urlparse(normalized_url)
    dbname = parsed.path.lstrip("/") if parsed.path else ""

    return {
        "scheme": parsed.scheme,
        "username": urllib.parse.unquote(parsed.username) if parsed.username else "",
        "password": urllib.parse.unquote(parsed.password) if parsed.password else "",
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 5432,
        "database": dbname,
        "normalized_url": normalized_url,
    }


def validate_datasource_host(
    host: str,
    is_demo: bool = False,
    database_name: str = "",
) -> None:
    """Validate that the target host does not resolve to private or loopback ranges.
    
    Rule:
    Reject hosts that resolve to private or loopback ranges unless the host
    is the authorized demo database service name.
    """
    cleaned_host = host.strip().lower()

    # Allow authorized demo database hosts if it is explicitly the demo database
    if is_demo or database_name == "retail_demo":
        if cleaned_host in AUTHORIZED_DEMO_HOSTS or cleaned_host == os.getenv("DEMO_DB_HOST", "postgres").lower():
            return

    # Check if host string itself is localhost or loopback
    if cleaned_host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        raise ValueError(
            f"Host '{host}' resolves to restricted loopback address. "
            "Connecting to private or loopback hosts is prohibited."
        )

    # Perform DNS resolution to inspect all IP addresses
    try:
        addr_info = socket.getaddrinfo(cleaned_host, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve host '{host}': {exc}") from exc

    resolved_ips: set[str] = set()
    for entry in addr_info:
        sockaddr = entry[4]
        ip_str = sockaddr[0]
        resolved_ips.add(ip_str)

    if not resolved_ips:
        raise ValueError(f"Host '{host}' did not resolve to any network addresses.")

    for ip_str in resolved_ips:
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise ValueError(f"Invalid resolved IP address '{ip_str}' for host '{host}'.") from exc

        # WHY: Reject RFC 1918 private subnets, loopbacks, link-local, and reserved ranges
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            raise ValueError(
                f"Host '{host}' resolves to restricted address '{ip_str}' (private or loopback range). "
                "Custom datasources are forbidden from targeting internal network ranges."
            )


def verify_readonly_credentials(conn: psycopg.Connection) -> None:
    """Verify that the database connection user is strictly read-only.
    
    Checks:
    1. Not superuser, cannot create db, cannot create role.
    2. Has no CREATE privilege on database or public schema.
    3. Has 0 INSERT, UPDATE, DELETE, or TRUNCATE privileges on public tables.
    """
    with conn.cursor() as cur:
        # 1. Superuser / administrative capabilities check
        cur.execute(
            """
            SELECT coalesce(rolsuper, false), coalesce(rolcreaterole, false), coalesce(rolcreatedb, false)
            FROM pg_roles
            WHERE rolname = current_user;
            """
        )
        row = cur.fetchone()
        if row:
            rolsuper, rolcreaterole, rolcreatedb = row
            if rolsuper or rolcreaterole or rolcreatedb:
                raise ValueError(
                    "Write-capable credentials rejected: user possesses administrative roles "
                    "(superuser, createrole, or createdb)."
                )

        # 2. Database and Schema CREATE privilege check
        cur.execute(
            """
            SELECT has_database_privilege(current_user, current_database(), 'CREATE'),
                   has_schema_privilege(current_user, 'public', 'CREATE');
            """
        )
        db_priv, schema_priv = cur.fetchone()
        if db_priv or schema_priv:
            raise ValueError(
                "Write-capable credentials rejected: user has CREATE privilege on database or schema."
            )

        # 3. Table write privileges (INSERT, UPDATE, DELETE, TRUNCATE)
        cur.execute(
            """
            SELECT count(*)
            FROM information_schema.table_privileges
            WHERE (grantee = current_user OR grantee = 'PUBLIC')
              AND table_schema = 'public'
              AND privilege_type IN ('INSERT', 'UPDATE', 'DELETE', 'TRUNCATE');
            """
        )
        write_count = cur.fetchone()[0]
        if write_count > 0:
            raise ValueError(
                f"Write-capable credentials rejected: user has {write_count} write privilege grants "
                "(INSERT, UPDATE, DELETE, or TRUNCATE) on database tables."
            )


def introspect_database_schema(
    connection_url: str,
    is_demo: bool = False,
    connect_timeout_seconds: int = 5,
) -> dict[str, Any]:
    """Introspect tables, columns, constraints, and generate a draft glossary.
    
    Args:
        connection_url: PostgreSQL connection URL.
        is_demo: Boolean indicating if this is the internal demo database.
        connect_timeout_seconds: Hard connection timeout limit (default 5s).
        
    Returns:
        Dictionary containing:
        - schema_metadata: Dict with tables, columns, primary_keys, foreign_keys.
        - draft_glossary: Semantic glossary dictionary with empty descriptions.
        - tables_count: Total introspected tables.
        - columns_count: Total introspected columns.
        - is_ready: Boolean (False for freshly generated draft glossary).
    """
    parsed = parse_connection_url(connection_url)
    validate_datasource_host(parsed["host"], is_demo=is_demo, database_name=parsed["database"])

    # Format URL for psycopg with connect_timeout parameter
    base_url = parsed["normalized_url"]
    conn_params: dict[str, Any] = {"connect_timeout": connect_timeout_seconds}

    try:
        with psycopg.connect(base_url, **conn_params) as conn:
            # Enforce read-only credentials check
            verify_readonly_credentials(conn)

            with conn.cursor() as cur:
                # 1. Introspect all public base tables
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_type = 'BASE TABLE'
                    ORDER BY table_name;
                    """
                )
                table_rows = cur.fetchall()
                tables: list[str] = [r[0] for r in table_rows]

                # 2. Introspect columns for all tables
                cur.execute(
                    """
                    SELECT table_name, column_name, data_type, is_nullable, ordinal_position
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    ORDER BY table_name, ordinal_position;
                    """
                )
                col_rows = cur.fetchall()

                columns_by_table: dict[str, list[dict[str, Any]]] = {t: [] for t in tables}
                for t_name, c_name, d_type, is_null, ord_pos in col_rows:
                    if t_name in columns_by_table:
                        columns_by_table[t_name].append({
                            "name": c_name,
                            "type": d_type,
                            "nullable": is_null == "YES",
                            "position": ord_pos,
                        })

                # 3. Introspect Primary Keys (using pg_constraint for full visibility under read-only roles)
                cur.execute(
                    """
                    SELECT
                        rel.relname AS table_name,
                        att.attname AS column_name
                    FROM pg_constraint con
                    JOIN pg_class rel ON rel.oid = con.conrelid
                    JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
                    JOIN pg_attribute att ON att.attrelid = rel.oid AND att.attnum = ANY(con.conkey)
                    WHERE con.contype = 'p'
                      AND nsp.nspname = 'public'
                    ORDER BY rel.relname, att.attnum;
                    """
                )
                pk_rows = cur.fetchall()
                pks_by_table: dict[str, list[str]] = {t: [] for t in tables}
                for t_name, c_name in pk_rows:
                    if t_name in pks_by_table:
                        pks_by_table[t_name].append(c_name)

                # 4. Introspect Foreign Keys (using pg_constraint for full visibility under read-only roles)
                cur.execute(
                    """
                    SELECT
                        src_rel.relname AS source_table,
                        src_att.attname AS source_column,
                        tgt_rel.relname AS target_table,
                        tgt_att.attname AS target_column
                    FROM pg_constraint con
                    JOIN pg_class src_rel ON src_rel.oid = con.conrelid
                    JOIN pg_namespace src_nsp ON src_nsp.oid = src_rel.relnamespace
                    JOIN pg_class tgt_rel ON tgt_rel.oid = con.confrelid
                    JOIN pg_attribute src_att ON src_att.attrelid = src_rel.oid AND src_att.attnum = con.conkey[1]
                    JOIN pg_attribute tgt_att ON tgt_att.attrelid = tgt_rel.oid AND tgt_att.attnum = con.confkey[1]
                    WHERE con.contype = 'f'
                      AND src_nsp.nspname = 'public'
                    ORDER BY src_rel.relname;
                    """
                )
                fk_rows = cur.fetchall()
                fks_by_table: dict[str, list[dict[str, str]]] = {t: [] for t in tables}
                for s_table, s_col, t_table, t_col in fk_rows:
                    if s_table in fks_by_table:
                        fks_by_table[s_table].append({
                            "column": s_col,
                            "references_table": t_table,
                            "references_column": t_col,
                        })

    except psycopg.OperationalError as exc:
        raise ConnectionError(f"Database connection failed: {exc}") from exc

    # Compile structured schema metadata
    schema_metadata: dict[str, Any] = {
        "tables": {
            t: {
                "columns": columns_by_table.get(t, []),
                "primary_keys": pks_by_table.get(t, []),
                "foreign_keys": fks_by_table.get(t, []),
            }
            for t in tables
        }
    }

    # Generate draft glossary with EMPTY descriptions for admin completion
    draft_glossary: dict[str, Any] = {
        "tables": {
            t: {
                "description": "",  # Empty draft description required to be filled by admin
                "columns": {
                    col["name"]: {
                        "description": "",  # Empty draft description
                        "data_type": col["type"],
                        "sample_values": [],
                        "synonyms": [],
                    }
                    for col in columns_by_table.get(t, [])
                },
            }
            for t in tables
        }
    }

    total_cols = sum(len(c) for c in columns_by_table.values())

    return {
        "schema_metadata": schema_metadata,
        "draft_glossary": draft_glossary,
        "tables_count": len(tables),
        "columns_count": total_cols,
        "is_ready": False,  # False until admin completes all descriptions
    }
