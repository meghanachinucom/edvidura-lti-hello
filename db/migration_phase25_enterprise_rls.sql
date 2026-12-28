-- Phase 2.5: Enterprise / engine tenant RLS remediation (DEC-006).
-- Additive, idempotent. Does NOT rewrite historical migrations.
--
-- Applies ENABLE + FORCE ROW LEVEL SECURITY and the canonical
--   tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
-- policy to confirmed tenant-owned tables that lacked RLS.
--
-- Intentionally NOT covered here (see Phase 2.5 report):
--   tenants            — platform catalog
--   lti_platforms      — global LTI issuer/client discovery before tenant bind
--   shared_cache       — opaque protocol/state keys (not tenant-scoped)
--   translation_cache  — content-addressed (source_hash, locale); no tenant_id
--
-- Rollback considerations:
--   DROP POLICY IF EXISTS <table>_tenant_isolation ON <table>;
--   ALTER TABLE <table> NO FORCE ROW LEVEL SECURITY;
--   ALTER TABLE <table> DISABLE ROW LEVEL SECURITY;
--   Students: DROP COLUMN tenant_id only after confirming no dependent code.
--   Do not drop FKs while live app still writes tenant_id.
--
-- Apply via: python scripts/apply_migrations.py
-- Prefer owner DATABASE_URL for FK/NOT NULL validation; app role is fine for
-- policy DDL when the role owns the tables or has rights.

-- ---------------------------------------------------------------------------
-- Helper: apply canonical tenant isolation to one table (idempotent)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION edvidura_apply_tenant_rls(p_table regclass)
RETURNS void
LANGUAGE plpgsql
AS $$
DECLARE
    tbl text := (p_table::text);
    pol text;
BEGIN
    -- Strip optional schema qualifier for %I identifiers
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
-- 1) Fail closed if nullable tenant_id columns have NULL rows
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    bad bigint;
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'book_chapter_beats',
        'course_vocab_glossary',
        'learner_evidence_ledger',
        'learner_skill_mastery',
        'semantic_uri_links',
        'tutor_sessions',
        'user_voice_preferences'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NULL THEN
            CONTINUE;
        END IF;
        EXECUTE format(
            'SELECT count(*) FROM %I WHERE tenant_id IS NULL', t
        ) INTO bad;
        IF bad > 0 THEN
            RAISE EXCEPTION
                'Phase 2.5 RLS: % has % row(s) with NULL tenant_id — refuse to invent ownership; backfill explicitly before retry',
                t, bad;
        END IF;
    END LOOP;
END
$$;

-- ---------------------------------------------------------------------------
-- 2) Tighten nullable tenant_id → NOT NULL (after NULL check)
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF to_regclass('public.book_chapter_beats') IS NOT NULL THEN
        ALTER TABLE book_chapter_beats ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
    IF to_regclass('public.course_vocab_glossary') IS NOT NULL THEN
        ALTER TABLE course_vocab_glossary ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
    IF to_regclass('public.learner_evidence_ledger') IS NOT NULL THEN
        ALTER TABLE learner_evidence_ledger ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
    IF to_regclass('public.learner_skill_mastery') IS NOT NULL THEN
        ALTER TABLE learner_skill_mastery ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
    IF to_regclass('public.semantic_uri_links') IS NOT NULL THEN
        ALTER TABLE semantic_uri_links ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
    IF to_regclass('public.tutor_sessions') IS NOT NULL THEN
        ALTER TABLE tutor_sessions ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
    IF to_regclass('public.user_voice_preferences') IS NOT NULL THEN
        ALTER TABLE user_voice_preferences ALTER COLUMN tenant_id SET NOT NULL;
    END IF;
END
$$;

-- ---------------------------------------------------------------------------
-- 3) Students: denormalize authoritative tenant_id from institutions
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    orphan bigint;
BEGIN
    IF to_regclass('public.students') IS NULL
       OR to_regclass('public.institutions') IS NULL THEN
        RAISE NOTICE 'Phase 2.5: students/institutions missing — skip student tenant backfill';
        RETURN;
    END IF;

    ALTER TABLE students
        ADD COLUMN IF NOT EXISTS tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE;

    UPDATE students s
    SET tenant_id = i.tenant_id
    FROM institutions i
    WHERE s.institution_id = i.id
      AND s.tenant_id IS NULL;

    SELECT count(*) INTO orphan FROM students WHERE tenant_id IS NULL;
    IF orphan > 0 THEN
        RAISE EXCEPTION
            'Phase 2.5 RLS: % student row(s) lack institution→tenant mapping — refuse silent ownership',
            orphan;
    END IF;

    ALTER TABLE students ALTER COLUMN tenant_id SET NOT NULL;
    CREATE INDEX IF NOT EXISTS students_tenant_id_idx ON students (tenant_id);
END
$$;

-- ---------------------------------------------------------------------------
-- 4) Orphan tenant_id check + optional FK for enterprise tables (no invent)
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t text;
    bad bigint;
    con_name text;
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
        'institutions'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NULL THEN
            CONTINUE;
        END IF;
        EXECUTE format(
            'SELECT count(*) FROM %I x
             WHERE NOT EXISTS (SELECT 1 FROM tenants tn WHERE tn.id = x.tenant_id)',
            t
        ) INTO bad;
        IF bad > 0 THEN
            RAISE EXCEPTION
                'Phase 2.5 RLS: % has % row(s) with tenant_id not in tenants — refuse silent remap',
                t, bad;
        END IF;

        con_name := format('%s_tenant_id_fkey', t);
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = con_name
        ) THEN
            BEGIN
                EXECUTE format(
                    'ALTER TABLE %I
                     ADD CONSTRAINT %I
                     FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE',
                    t, con_name
                );
            EXCEPTION
                WHEN duplicate_object THEN
                    NULL; -- race / partial apply
            END;
        END IF;
    END LOOP;
END
$$;

-- ---------------------------------------------------------------------------
-- 5) Apply RLS to all confirmed tenant-owned tables
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        -- Enterprise suite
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
        -- Engine / content
        'book_chapter_beats',
        'course_vocab_glossary',
        'learner_evidence_ledger',
        'learner_skill_mastery',
        'semantic_uri_links',
        'tutor_sessions',
        'user_voice_preferences',
        -- Org
        'institutions',
        'students'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NOT NULL THEN
            PERFORM edvidura_apply_tenant_rls(t::regclass);
        END IF;
    END LOOP;
END
$$;

-- Keep helper for re-runs / ops; safe if already present.
GRANT EXECUTE ON FUNCTION edvidura_apply_tenant_rls(regclass) TO edvidura_app;
