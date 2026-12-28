-- Per-tenant institution profile settings (App API /institution).

CREATE TABLE IF NOT EXISTS tenant_institution_settings (
    tenant_id UUID PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    board TEXT NOT NULL DEFAULT '',
    default_language TEXT NOT NULL DEFAULT 'en-IN',
    passing_threshold INT NOT NULL DEFAULT 70
        CHECK (passing_threshold >= 0 AND passing_threshold <= 100),
    accreditation_code TEXT NOT NULL DEFAULT '',
    academic_year TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE tenant_institution_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_institution_settings FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_institution_settings_tenant_isolation
    ON tenant_institution_settings;
CREATE POLICY tenant_institution_settings_tenant_isolation
    ON tenant_institution_settings
    FOR ALL
    USING (
        tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
    );

GRANT SELECT, INSERT, UPDATE, DELETE ON tenant_institution_settings TO edvidura_app;
