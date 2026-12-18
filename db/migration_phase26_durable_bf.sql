-- Phase 2.6: Durable tenant-scoped BF / enterprise persistence alignment.
-- Additive. Does not rewrite historical migrations.
--
-- Goals:
--   1) Align enterprise_suite tables with application API record shapes.
--   2) Add missing unique keys for idempotent upserts.
--   3) Add adaptive_student_scores (no prior durable table).
--   4) Ensure ENABLE+FORCE RLS + canonical policy on any new tables.
--
-- Rollback:
--   DROP TABLE IF EXISTS adaptive_student_scores;
--   ALTER TABLE … DROP COLUMN IF EXISTS <added columns>;
--   Do not drop columns that later contain production data without a backup plan.
--
-- Apply: python scripts/apply_migrations.py

-- Demo-suite tenant used by BF tests / local demos (FK target for durable writes).
INSERT INTO tenants (id, slug, name, status)
VALUES (
    '11111111-1111-1111-1111-111111111111',
    'demo-suite',
    'Demo Suite (BF fixtures)',
    'active'
)
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Helper (idempotent) — same pattern as Phase 2.5
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION edvidura_apply_tenant_rls(p_table regclass)
RETURNS void
LANGUAGE plpgsql
AS $$
DECLARE
    tbl text := (p_table::text);
    pol text;
BEGIN
    tbl := regexp_replace(tbl, '^"|"$', '', 'g');
    IF position('.' in tbl) > 0 THEN
        tbl := split_part(tbl, '.', 2);
        tbl := regexp_replace(tbl, '^"|"$', '', 'g');
    END IF;
    pol := tbl || '_tenant_isolation';
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', tbl);
    EXECUTE format('DROP POLICY IF EXISTS %I ON %I', pol, tbl);
    EXECUTE format(
        'CREATE POLICY %I ON %I FOR ALL
           USING (
             tenant_id = NULLIF(current_setting(''app.tenant_id'', true), '''')::uuid
           )
           WITH CHECK (
             tenant_id = NULLIF(current_setting(''app.tenant_id'', true), '''')::uuid
           )',
        pol, tbl
    );
    EXECUTE format(
        'GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO edvidura_app',
        tbl
    );
END;
$$;

-- ---------------------------------------------------------------------------
-- Agents: external string ids + trigger counters
-- ---------------------------------------------------------------------------
ALTER TABLE intelligent_agents
    ADD COLUMN IF NOT EXISTS rule_key TEXT,
    ADD COLUMN IF NOT EXISTS trigger_count INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS last_evaluated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE intelligent_agents
SET rule_key = COALESCE(rule_key, id::text)
WHERE rule_key IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_intelligent_agents_tenant_rule_key
    ON intelligent_agents (tenant_id, rule_key);

-- ---------------------------------------------------------------------------
-- Grader: persist full submission document
-- ---------------------------------------------------------------------------
ALTER TABLE speedgrader_annotations
    ADD COLUMN IF NOT EXISTS student_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS student_name TEXT,
    ADD COLUMN IF NOT EXISTS assignment_title TEXT,
    ADD COLUMN IF NOT EXISTS overall_grade NUMERIC(6,2),
    ADD COLUMN IF NOT EXISTS instructor_notes TEXT,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_speedgrader_tenant_submission
    ON speedgrader_annotations (tenant_id, submission_id);

-- ---------------------------------------------------------------------------
-- Mastery paths: unique module per tenant
-- ---------------------------------------------------------------------------
CREATE UNIQUE INDEX IF NOT EXISTS uq_mastery_paths_tenant_module
    ON mastery_paths (tenant_id, module_id);

ALTER TABLE mastery_paths
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- ---------------------------------------------------------------------------
-- Adaptive student scores (new)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS adaptive_student_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    student_id VARCHAR(128) NOT NULL,
    score NUMERIC(8,2) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_adaptive_student_scores UNIQUE (tenant_id, student_id)
);
CREATE INDEX IF NOT EXISTS idx_adaptive_student_scores_tenant
    ON adaptive_student_scores (tenant_id);
SELECT edvidura_apply_tenant_rls('adaptive_student_scores'::regclass);

-- ---------------------------------------------------------------------------
-- Firehose: optional event_id natural key
-- ---------------------------------------------------------------------------
ALTER TABLE raw_event_stream
    ADD COLUMN IF NOT EXISTS event_id VARCHAR(64),
    ADD COLUMN IF NOT EXISTS object_id VARCHAR(256);

CREATE INDEX IF NOT EXISTS idx_raw_event_stream_event_id
    ON raw_event_stream (tenant_id, event_id);

-- ---------------------------------------------------------------------------
-- Blueprints
-- ---------------------------------------------------------------------------
ALTER TABLE blueprint_links
    ADD COLUMN IF NOT EXISTS blueprint_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_blueprint_links_tenant_bp
    ON blueprint_links (tenant_id, blueprint_id)
    WHERE blueprint_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Algorithmic minted variants
-- ---------------------------------------------------------------------------
ALTER TABLE algorithmic_questions
    ADD COLUMN IF NOT EXISTS variant_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS student_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_algo_q_tenant_variant
    ON algorithmic_questions (tenant_id, variant_id)
    WHERE variant_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Skill benchmarks: profile doc
-- ---------------------------------------------------------------------------
ALTER TABLE skill_benchmarks
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- ---------------------------------------------------------------------------
-- Compliance: richer fields
-- ---------------------------------------------------------------------------
ALTER TABLE compliance_requirements
    ADD COLUMN IF NOT EXISTS student_name TEXT,
    ADD COLUMN IF NOT EXISTS category TEXT,
    ADD COLUMN IF NOT EXISTS issued_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS days_remaining INT,
    ADD COLUMN IF NOT EXISTS refresher_module_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS refresher_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_compliance_tenant_ext_id
    ON compliance_requirements (tenant_id, id);

-- ---------------------------------------------------------------------------
-- Peer reviews: assignment document store
-- ---------------------------------------------------------------------------
ALTER TABLE peer_reviews
    ADD COLUMN IF NOT EXISTS assignment_doc JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS pair_id VARCHAR(64);

CREATE INDEX IF NOT EXISTS idx_peer_reviews_tenant_assign
    ON peer_reviews (tenant_id, assignment_id);

-- ---------------------------------------------------------------------------
-- Credentials: display fields
-- ---------------------------------------------------------------------------
ALTER TABLE verifiable_credentials
    ADD COLUMN IF NOT EXISTS recipient_name TEXT,
    ADD COLUMN IF NOT EXISTS issuer TEXT,
    ADD COLUMN IF NOT EXISTS qr_verification_url TEXT,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- ---------------------------------------------------------------------------
-- Credits ledger rows → keep ledger hash column alias
-- ---------------------------------------------------------------------------
ALTER TABLE academic_credit_ledger
    ADD COLUMN IF NOT EXISTS student_name TEXT,
    ADD COLUMN IF NOT EXISTS breakdown JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS conversion_rule TEXT,
    ADD COLUMN IF NOT EXISTS last_audited_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_ledger_tenant_student
    ON academic_credit_ledger (tenant_id, student_id);

-- ---------------------------------------------------------------------------
-- Sync change log: server_version
-- ---------------------------------------------------------------------------
ALTER TABLE sync_change_log
    ADD COLUMN IF NOT EXISTS server_version INT,
    ADD COLUMN IF NOT EXISTS entity_type VARCHAR(64),
    ADD COLUMN IF NOT EXISTS change_id VARCHAR(64);

CREATE INDEX IF NOT EXISTS idx_sync_change_log_tenant_ver
    ON sync_change_log (tenant_id, server_version);

-- ---------------------------------------------------------------------------
-- Proctoring: severity + details
-- ---------------------------------------------------------------------------
ALTER TABLE proctoring_incidents
    ADD COLUMN IF NOT EXISTS severity VARCHAR(32),
    ADD COLUMN IF NOT EXISTS details TEXT,
    ADD COLUMN IF NOT EXISTS incident_key VARCHAR(64);

CREATE INDEX IF NOT EXISTS idx_proctoring_tenant_session
    ON proctoring_incidents (tenant_id, session_id);

-- ---------------------------------------------------------------------------
-- Chat minted quizzes
-- ---------------------------------------------------------------------------
ALTER TABLE chat_minted_quizzes
    ADD COLUMN IF NOT EXISTS quiz_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_chat_minted_tenant_quiz
    ON chat_minted_quizzes (tenant_id, quiz_id)
    WHERE quiz_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Dynamic ebook summaries
-- ---------------------------------------------------------------------------
ALTER TABLE dynamic_ebook_summaries
    ADD COLUMN IF NOT EXISTS notes_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_ebook_summaries_tenant_notes
    ON dynamic_ebook_summaries (tenant_id, notes_id)
    WHERE notes_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Topic bots already unique (tenant_id, chapter_id)
-- ---------------------------------------------------------------------------
ALTER TABLE topic_bot_configs
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- ---------------------------------------------------------------------------
-- Sim-to-real: align with application dual-write columns
-- ---------------------------------------------------------------------------
ALTER TABLE sim_to_real_transfers
    ADD COLUMN IF NOT EXISTS student_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS simulation_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS physical_task_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS real_score NUMERIC(5,2),
    ADD COLUMN IF NOT EXISTS transfer_delta NUMERIC(6,2),
    ADD COLUMN IF NOT EXISTS efficiency_ratio NUMERIC(6,3),
    ADD COLUMN IF NOT EXISTS readiness_tier VARCHAR(64),
    ADD COLUMN IF NOT EXISTS evaluator_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS notes TEXT,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW(),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- Backfill student_id from user_id where missing
UPDATE sim_to_real_transfers
SET student_id = COALESCE(student_id, user_id)
WHERE student_id IS NULL AND user_id IS NOT NULL;

UPDATE sim_to_real_transfers
SET real_score = COALESCE(real_score, real_workshop_score)
WHERE real_score IS NULL AND real_workshop_score IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Apprenticeship: align with application dual-write columns
-- ---------------------------------------------------------------------------
ALTER TABLE apprenticeship_filing_records
    ADD COLUMN IF NOT EXISTS filing_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS apprentice_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS wage_tier INT,
    ADD COLUMN IF NOT EXISTS on_the_job_hours NUMERIC(8,1),
    ADD COLUMN IF NOT EXISTS classroom_hours NUMERIC(8,1),
    ADD COLUMN IF NOT EXISTS total_hours NUMERIC(8,1),
    ADD COLUMN IF NOT EXISTS sponsor_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS occupation_code VARCHAR(64),
    ADD COLUMN IF NOT EXISTS period_start DATE,
    ADD COLUMN IF NOT EXISTS period_end DATE,
    ADD COLUMN IF NOT EXISTS filing_timestamp TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS verification_hash VARCHAR(128),
    ADD COLUMN IF NOT EXISTS compliance_status VARCHAR(64),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE apprenticeship_filing_records
SET filing_id = COALESCE(filing_id, id::text),
    apprentice_id = COALESCE(apprentice_id, student_id)
WHERE filing_id IS NULL OR apprentice_id IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_apprenticeship_tenant_filing
    ON apprenticeship_filing_records (tenant_id, filing_id)
    WHERE filing_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Video cue points: natural key
-- ---------------------------------------------------------------------------
ALTER TABLE video_cue_points
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- ---------------------------------------------------------------------------
-- Re-assert RLS on all enterprise tables touched (idempotent)
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'intelligent_agents',
        'speedgrader_annotations',
        'mastery_paths',
        'raw_event_stream',
        'blueprint_links',
        'algorithmic_questions',
        'skill_benchmarks',
        'compliance_requirements',
        'peer_reviews',
        'video_cue_points',
        'verifiable_credentials',
        'academic_credit_ledger',
        'sync_change_log',
        'proctoring_incidents',
        'chat_minted_quizzes',
        'dynamic_ebook_summaries',
        'topic_bot_configs',
        'sim_to_real_transfers',
        'apprenticeship_filing_records',
        'adaptive_student_scores'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NOT NULL THEN
            PERFORM edvidura_apply_tenant_rls(t::regclass);
        END IF;
    END LOOP;
END
$$;
