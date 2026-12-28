-- Phase 2.6 Group 4 — Assessment, compliance & collaboration durability hardening.
-- Additive. Does not rewrite historical migrations.
--
-- Covers: proctoring, peer review, credits, grader, compliance, sync,
-- blueprints, algorithmic quizzes, skill benchmarks, coach minted quizzes.
--
-- Safety: refuses unique indexes when ambiguous duplicates exist.
-- Never silently deletes or merges historical rows.
--
-- Rollback (manual):
--   DROP INDEX IF EXISTS uq_peer_assignment_shell;
--   DROP INDEX IF EXISTS uq_compliance_tenant_record_key;
--   DROP INDEX IF EXISTS uq_skill_benchmarks_tenant_user_skill;
--   DROP INDEX IF EXISTS uq_proctoring_tenant_incident_key;
--   DROP INDEX IF EXISTS uq_sync_change_tenant_change_id;
--   DROP TABLE IF EXISTS sync_tenant_state;
--   DROP TABLE IF EXISTS academic_credit_awards;
--   ALTER TABLE compliance_requirements DROP COLUMN IF EXISTS record_key;
--   (RLS policies remain — do not drop.)
--
-- Apply: python scripts/apply_migrations.py

-- ---------------------------------------------------------------------------
-- Peer reviews: one assignment-document shell row per tenant assignment
-- ---------------------------------------------------------------------------
-- Disambiguate historical duplicate assignment shells without deleting.
WITH ranked AS (
    SELECT id,
           row_number() OVER (
               PARTITION BY tenant_id, assignment_id
               ORDER BY created_at ASC NULLS LAST, id ASC
           ) AS rn
    FROM peer_reviews
    WHERE pair_id IS NULL OR pair_id = '__assignment__'
)
UPDATE peer_reviews p
SET pair_id = '__assignment_legacy_' || p.id::text
FROM ranked r
WHERE p.id = r.id AND r.rn > 1;

DO $$
DECLARE
    dup_groups bigint;
BEGIN
    IF to_regclass('public.peer_reviews') IS NULL THEN
        RETURN;
    END IF;
    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, assignment_id
        FROM peer_reviews
        WHERE pair_id IS NULL OR pair_id = '__assignment__'
        GROUP BY tenant_id, assignment_id
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G4: % duplicate peer assignment shells — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_peer_assignment_shell
    ON peer_reviews (tenant_id, assignment_id)
    WHERE pair_id IS NULL OR pair_id = '__assignment__';

-- ---------------------------------------------------------------------------
-- Compliance: durable string record_key (API id like comp-01)
-- ---------------------------------------------------------------------------
ALTER TABLE compliance_requirements
    ADD COLUMN IF NOT EXISTS record_key VARCHAR(128);

UPDATE compliance_requirements
SET record_key = COALESCE(NULLIF(btrim(record_key), ''), id::text)
WHERE record_key IS NULL OR btrim(record_key) = '';

-- Disambiguate duplicate natural keys without deleting.
WITH ranked AS (
    SELECT id,
           row_number() OVER (
               PARTITION BY tenant_id, record_key
               ORDER BY created_at ASC NULLS LAST, id ASC
           ) AS rn
    FROM compliance_requirements
)
UPDATE compliance_requirements c
SET record_key = c.record_key || '-' || c.id::text
FROM ranked r
WHERE c.id = r.id AND r.rn > 1;

DO $$
DECLARE
    null_keys bigint;
    dup_groups bigint;
BEGIN
    IF to_regclass('public.compliance_requirements') IS NULL THEN
        RETURN;
    END IF;
    SELECT count(*) INTO null_keys
    FROM compliance_requirements
    WHERE record_key IS NULL OR btrim(record_key) = '';
    IF null_keys > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G4: % compliance rows missing record_key',
            null_keys;
    END IF;
    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, record_key
        FROM compliance_requirements
        GROUP BY tenant_id, record_key
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G4: % duplicate compliance record_key groups — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_compliance_tenant_record_key
    ON compliance_requirements (tenant_id, record_key);

-- ---------------------------------------------------------------------------
-- Skill benchmarks: upsert identity
-- ---------------------------------------------------------------------------
WITH ranked AS (
    SELECT id,
           row_number() OVER (
               PARTITION BY tenant_id, user_id, skill_code
               ORDER BY recorded_at ASC NULLS LAST, id ASC
           ) AS rn
    FROM skill_benchmarks
)
UPDATE skill_benchmarks s
SET skill_code = s.skill_code || '-legacy-' || s.id::text
FROM ranked r
WHERE s.id = r.id AND r.rn > 1;

DO $$
DECLARE
    dup_groups bigint;
BEGIN
    IF to_regclass('public.skill_benchmarks') IS NULL THEN
        RETURN;
    END IF;
    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, user_id, skill_code
        FROM skill_benchmarks
        GROUP BY tenant_id, user_id, skill_code
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G4: % duplicate skill benchmark groups — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_skill_benchmarks_tenant_user_skill
    ON skill_benchmarks (tenant_id, user_id, skill_code);

-- ---------------------------------------------------------------------------
-- Proctoring: optional idempotent incident_key
-- ---------------------------------------------------------------------------
CREATE UNIQUE INDEX IF NOT EXISTS uq_proctoring_tenant_incident_key
    ON proctoring_incidents (tenant_id, incident_key)
    WHERE incident_key IS NOT NULL AND btrim(incident_key) <> '';

-- ---------------------------------------------------------------------------
-- Sync: tenant clock state + unique change_id
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sync_tenant_state (
    tenant_id UUID PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
    server_version INT NOT NULL DEFAULT 100,
    client_clocks JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_sync_change_tenant_change_id
    ON sync_change_log (tenant_id, change_id)
    WHERE change_id IS NOT NULL AND btrim(change_id) <> '';

-- ---------------------------------------------------------------------------
-- Credits: append-only award rows for idempotent issuance
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS academic_credit_awards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    student_id VARCHAR(128) NOT NULL,
    award_key VARCHAR(128) NOT NULL,
    activity_name TEXT NOT NULL,
    hours NUMERIC(8,2) NOT NULL,
    credits NUMERIC(8,2) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_credit_awards_tenant_student_key
        UNIQUE (tenant_id, student_id, award_key)
);
CREATE INDEX IF NOT EXISTS idx_credit_awards_tenant_student
    ON academic_credit_awards (tenant_id, student_id);

-- ---------------------------------------------------------------------------
-- Re-assert FORCE RLS
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t text;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_proc WHERE proname = 'edvidura_apply_tenant_rls') THEN
        RAISE NOTICE 'edvidura_apply_tenant_rls missing — skip RLS re-assert';
        RETURN;
    END IF;
    FOREACH t IN ARRAY ARRAY[
        'speedgrader_annotations',
        'blueprint_links',
        'algorithmic_questions',
        'skill_benchmarks',
        'compliance_requirements',
        'peer_reviews',
        'academic_credit_ledger',
        'academic_credit_awards',
        'sync_change_log',
        'sync_tenant_state',
        'proctoring_incidents',
        'chat_minted_quizzes'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NOT NULL THEN
            PERFORM edvidura_apply_tenant_rls(t::regclass);
        END IF;
    END LOOP;
END
$$;
