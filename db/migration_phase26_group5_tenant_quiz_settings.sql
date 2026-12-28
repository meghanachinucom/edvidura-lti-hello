-- Phase 2.6 Group 5 follow-up — Tenant quiz settings durability.
-- Additive. Does not rewrite historical migrations.
--
-- Moves teacher quiz difficulty / complexity / max_attempts out of
-- LAUNCH_CACHE / shared_cache (TTL cache, no tenant RLS) into a
-- tenant-owned PostgreSQL table with FORCE RLS.
--
-- Safety: new table only; does not delete shared_cache rows (they expire).
-- Refuse nothing — empty table is valid (defaults apply in application).
--
-- Rollback (manual):
--   DROP TABLE IF EXISTS tenant_quiz_settings;
--
-- Apply: python scripts/apply_migrations.py

CREATE TABLE IF NOT EXISTS tenant_quiz_settings (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    difficulty VARCHAR(32) NOT NULL DEFAULT 'auto',
    complexity VARCHAR(32) NOT NULL DEFAULT 'auto',
    max_attempts INT NOT NULL DEFAULT 3,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id),
    CONSTRAINT tenant_quiz_settings_max_attempts_range
        CHECK (max_attempts >= 1 AND max_attempts <= 20)
);

CREATE INDEX IF NOT EXISTS idx_tenant_quiz_settings_updated
    ON tenant_quiz_settings (updated_at DESC);

ALTER TABLE tenant_quiz_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_quiz_settings FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_quiz_settings_tenant_isolation ON tenant_quiz_settings;
CREATE POLICY tenant_quiz_settings_tenant_isolation ON tenant_quiz_settings
    FOR ALL
    USING (
        tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
    );

GRANT SELECT, INSERT, UPDATE, DELETE ON tenant_quiz_settings TO edvidura_app;
