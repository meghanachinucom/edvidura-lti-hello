-- Ensure edvidura_app grants + safety asserts (NO password embedded).
--
-- Password creation/rotation is FAIL CLOSED via:
--   APP_ROLE_PASSWORD=… DATABASE_URL=<owner> python scripts/ensure_app_role.py
--
-- This SQL file only adjusts grants and proves NOSUPERUSER / NOBYPASSRLS.
-- It will NOT create the role with a placeholder password.
--
-- Example (after ensure_app_role.py):
--   psql "$OWNER_DATABASE_URL" -v ON_ERROR_STOP=1 -f db/ensure_app_role.sql

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'edvidura_app') THEN
        RAISE EXCEPTION
            'edvidura_app does not exist — run scripts/ensure_app_role.py with APP_ROLE_PASSWORD set';
    END IF;
    ALTER ROLE edvidura_app NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT;
END
$$;

GRANT USAGE ON SCHEMA public TO edvidura_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO edvidura_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO edvidura_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO edvidura_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO edvidura_app;

DO $$
BEGIN
    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO edvidura_app',
        current_database()
    );
END
$$;

DO $$
DECLARE
    bypass boolean;
    super boolean;
    inherit boolean;
BEGIN
    SELECT rolbypassrls, rolsuper, rolinherit
      INTO bypass, super, inherit
    FROM pg_roles WHERE rolname = 'edvidura_app';
    IF bypass OR super OR inherit THEN
        RAISE EXCEPTION
            'edvidura_app must be NOSUPERUSER NOBYPASSRLS NOINHERIT (bypass=%, super=%, inherit=%)',
            bypass, super, inherit;
    END IF;
END
$$;
