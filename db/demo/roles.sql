-- Role configuration for QueryMind read-only database exploration
-- WHY: Enforces non-negotiable safety guardrails: 5s timeout, no write, no DDL, no temporary tables

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'qm_readonly') THEN
    CREATE ROLE qm_readonly WITH LOGIN PASSWORD 'qm_readonly_secret';
  END IF;
END
$$;

-- Set default statement timeout to 5 seconds
ALTER ROLE qm_readonly SET statement_timeout = '5s';

-- Revoke all schema creation and temporary table capabilities
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM qm_readonly;
REVOKE CREATE ON SCHEMA public FROM qm_readonly;

REVOKE TEMPORARY ON DATABASE retail_demo FROM PUBLIC;
REVOKE TEMPORARY ON DATABASE retail_demo FROM qm_readonly;

-- Grant USAGE exclusively on schema public
GRANT USAGE ON SCHEMA public TO qm_readonly;

-- Revoke any preexisting write or execute permissions
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM qm_readonly;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM qm_readonly;
REVOKE ALL PRIVILEGES ON ALL ROUTINES IN SCHEMA public FROM qm_readonly;

-- Grant SELECT only on exactly the 8 Charminar Mart demo tables
GRANT SELECT ON TABLE branches, customers, categories, products, orders, order_items, payments, returns TO qm_readonly;
