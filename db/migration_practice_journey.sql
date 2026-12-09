-- Practice Journey: tenant-scoped evidence loop (welding-first).
-- Learners keyed by LTI subject; AI evaluation is suggestion-only JSON.

CREATE TABLE IF NOT EXISTS practice_learners (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    subject TEXT NOT NULL,
    theory_done BOOLEAN NOT NULL DEFAULT false,
    safety_done BOOLEAN NOT NULL DEFAULT false,
    drills_done BOOLEAN NOT NULL DEFAULT false,
    safety_confirmed_by TEXT NOT NULL DEFAULT '',
    consent_recording BOOLEAN NOT NULL DEFAULT false,
    goal TEXT NOT NULL DEFAULT '',
    pace TEXT NOT NULL DEFAULT 'normal'
        CHECK (pace IN ('slow', 'normal', 'fast')),
    streak_days INT NOT NULL DEFAULT 0,
    pass_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, subject)
);

CREATE INDEX IF NOT EXISTS practice_learners_tenant_subject_idx
    ON practice_learners (tenant_id, subject);

ALTER TABLE practice_learners ENABLE ROW LEVEL SECURITY;
ALTER TABLE practice_learners FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS practice_learners_tenant_isolation ON practice_learners;
CREATE POLICY practice_learners_tenant_isolation ON practice_learners
    FOR ALL
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE, DELETE ON practice_learners TO edvidura_app;

CREATE TABLE IF NOT EXISTS practice_evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    subject TEXT NOT NULL,
    learner_name TEXT NOT NULL DEFAULT '',
    task_id TEXT NOT NULL,
    scenario TEXT NOT NULL DEFAULT 'welding'
        CHECK (scenario IN ('welding', 'automotive')),
    media_kind TEXT NOT NULL DEFAULT 'photo'
        CHECK (media_kind IN ('photo', 'video')),
    media_ref TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('submitted', 'queued', 'decided', 'rejected_media')),
    quality_ok BOOLEAN NOT NULL DEFAULT true,
    quality_note TEXT NOT NULL DEFAULT '',
    pretend BOOLEAN NOT NULL DEFAULT false,
    attempt_meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    evaluation JSONB,
    decision JSONB,
    plan JSONB NOT NULL DEFAULT '[]'::jsonb,
    comparison_trend TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS practice_evidence_tenant_subject_idx
    ON practice_evidence (tenant_id, subject, created_at DESC);

CREATE INDEX IF NOT EXISTS practice_evidence_tenant_queue_idx
    ON practice_evidence (tenant_id, status, pretend, created_at DESC);

CREATE INDEX IF NOT EXISTS practice_evidence_tenant_task_idx
    ON practice_evidence (tenant_id, task_id, subject, created_at DESC);

ALTER TABLE practice_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE practice_evidence FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS practice_evidence_tenant_isolation ON practice_evidence;
CREATE POLICY practice_evidence_tenant_isolation ON practice_evidence
    FOR ALL
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE, DELETE ON practice_evidence TO edvidura_app;
