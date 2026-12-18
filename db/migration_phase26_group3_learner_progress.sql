-- Phase 2.6 Group 3 — Durable learner progress & personalization hardening.
-- Additive. Does not rewrite historical migrations.
--
-- Covers: adaptive scores/paths, mastery tutor, evidence ledger,
-- voice preferences, book beats, ebook summaries.
--
-- Safety: refuses unique indexes when ambiguous duplicates exist.
-- Never silently deletes or merges historical rows.
--
-- Rollback (manual):
--   DROP INDEX IF EXISTS uq_evidence_idempotent;
--   DROP INDEX IF EXISTS uq_book_beats_tenant_manual_ch_beat;
--   DROP INDEX IF EXISTS uq_ebook_summaries_tenant_notes_nn;
--   ALTER TABLE dynamic_ebook_summaries DROP COLUMN IF EXISTS subject;
--   ALTER TABLE learner_evidence_ledger DROP COLUMN IF EXISTS evidence_key;
--   ALTER TABLE tutor_sessions DROP COLUMN IF EXISTS session_key;
--   ALTER TABLE tutor_sessions DROP COLUMN IF EXISTS row_version;
--   (RLS policies remain — do not drop.)
--
-- Apply: python scripts/apply_migrations.py

-- ---------------------------------------------------------------------------
-- Evidence: idempotency key + uniqueness
-- ---------------------------------------------------------------------------
ALTER TABLE learner_evidence_ledger
    ADD COLUMN IF NOT EXISTS evidence_key VARCHAR(128),
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

-- Backfill natural key; preserve ALL historical rows by disambiguating
-- duplicates with row id (no delete/merge). Future inserts use the natural
-- key alone for idempotency via ON CONFLICT.
UPDATE learner_evidence_ledger
SET evidence_key = md5(
        coalesce(subject, '') || '|' ||
        coalesce(competency_uri, '') || '|' ||
        coalesce(evidence_source, '') || '|' ||
        coalesce(source_uri, '')
    )
WHERE evidence_key IS NULL OR btrim(evidence_key) = '';

-- Disambiguate pre-existing duplicate natural keys without deleting rows.
WITH ranked AS (
    SELECT id,
           row_number() OVER (
               PARTITION BY tenant_id, evidence_key
               ORDER BY recorded_at ASC NULLS LAST, id ASC
           ) AS rn
    FROM learner_evidence_ledger
)
UPDATE learner_evidence_ledger e
SET evidence_key = e.evidence_key || '-' || e.id::text
FROM ranked r
WHERE e.id = r.id AND r.rn > 1;

DO $$
DECLARE
    null_keys bigint;
    dup_groups bigint;
BEGIN
    IF to_regclass('public.learner_evidence_ledger') IS NULL THEN
        RETURN;
    END IF;

    SELECT count(*) INTO null_keys
    FROM learner_evidence_ledger
    WHERE evidence_key IS NULL OR btrim(evidence_key) = '';
    IF null_keys > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G3: % evidence rows missing evidence_key — backfill before unique index',
            null_keys;
    END IF;

    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, evidence_key
        FROM learner_evidence_ledger
        GROUP BY tenant_id, evidence_key
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G3: % duplicate (tenant_id, evidence_key) groups remain after disambiguation — manual reconcile required',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_evidence_idempotent
    ON learner_evidence_ledger (tenant_id, evidence_key);

CREATE INDEX IF NOT EXISTS idx_evidence_subject_recorded
    ON learner_evidence_ledger (tenant_id, subject, recorded_at DESC);

-- ---------------------------------------------------------------------------
-- Tutor sessions: durable session_key + optimistic version
-- ---------------------------------------------------------------------------
ALTER TABLE tutor_sessions
    ADD COLUMN IF NOT EXISTS session_key VARCHAR(128),
    ADD COLUMN IF NOT EXISTS row_version INT NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE tutor_sessions
SET session_key = COALESCE(NULLIF(btrim(session_key), ''), id::text)
WHERE session_key IS NULL OR btrim(session_key) = '';

DO $$
DECLARE
    dup_groups bigint;
BEGIN
    IF to_regclass('public.tutor_sessions') IS NULL THEN
        RETURN;
    END IF;
    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, session_key
        FROM tutor_sessions
        WHERE session_key IS NOT NULL
        GROUP BY tenant_id, session_key
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G3: % duplicate (tenant_id, session_key) groups — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_tutor_sessions_tenant_key
    ON tutor_sessions (tenant_id, session_key);

-- ---------------------------------------------------------------------------
-- Book beats: tenant-scoped natural key
-- ---------------------------------------------------------------------------
-- Disambiguate historical duplicate beats without deleting: assign globally
-- unique high beat_index values to rn>1 rows (preserve all history).
WITH ranked AS (
    SELECT id,
           row_number() OVER (
               PARTITION BY tenant_id, manual_id, chapter_index, beat_index
               ORDER BY created_at ASC NULLS LAST, id ASC
           ) AS rn,
           row_number() OVER (ORDER BY id) AS global_rn
    FROM book_chapter_beats
)
UPDATE book_chapter_beats b
SET beat_index = 1000000 + ranked.global_rn
FROM ranked
WHERE b.id = ranked.id AND ranked.rn > 1;

DO $$
DECLARE
    dup_groups bigint;
BEGIN
    IF to_regclass('public.book_chapter_beats') IS NULL THEN
        RETURN;
    END IF;
    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, manual_id, chapter_index, beat_index
        FROM book_chapter_beats
        GROUP BY tenant_id, manual_id, chapter_index, beat_index
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G3: % duplicate beat groups remain after disambiguation — manual reconcile required',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_book_beats_tenant_manual_ch_beat
    ON book_chapter_beats (tenant_id, manual_id, chapter_index, beat_index);

CREATE INDEX IF NOT EXISTS idx_book_beats_tenant_manual
    ON book_chapter_beats (tenant_id, manual_id);

-- ---------------------------------------------------------------------------
-- Ebook summaries: notes_id uniqueness + subject ownership column
-- ---------------------------------------------------------------------------
ALTER TABLE dynamic_ebook_summaries
    ADD COLUMN IF NOT EXISTS subject VARCHAR(128);

UPDATE dynamic_ebook_summaries
SET notes_id = COALESCE(NULLIF(btrim(notes_id), ''), id::text),
    subject = COALESCE(NULLIF(btrim(subject), ''), user_id)
WHERE notes_id IS NULL OR btrim(notes_id) = ''
   OR subject IS NULL OR btrim(subject) = '';

DO $$
DECLARE
    null_ids bigint;
    dup_groups bigint;
BEGIN
    IF to_regclass('public.dynamic_ebook_summaries') IS NULL THEN
        RETURN;
    END IF;
    SELECT count(*) INTO null_ids
    FROM dynamic_ebook_summaries
    WHERE notes_id IS NULL OR btrim(notes_id) = '';
    IF null_ids > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G3: % summary rows missing notes_id — backfill before unique index',
            null_ids;
    END IF;
    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, notes_id
        FROM dynamic_ebook_summaries
        GROUP BY tenant_id, notes_id
        HAVING count(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G3: % duplicate (tenant_id, notes_id) groups — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_ebook_summaries_tenant_notes_nn
    ON dynamic_ebook_summaries (tenant_id, notes_id);

CREATE INDEX IF NOT EXISTS idx_ebook_summaries_tenant_subject
    ON dynamic_ebook_summaries (tenant_id, COALESCE(subject, user_id));

-- ---------------------------------------------------------------------------
-- Adaptive score query helper index (unique already exists)
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_adaptive_scores_tenant_student
    ON adaptive_student_scores (tenant_id, student_id);

ALTER TABLE learner_skill_mastery
    ADD COLUMN IF NOT EXISTS row_version INT NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS doc JSONB NOT NULL DEFAULT '{}'::jsonb;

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
        'mastery_paths',
        'adaptive_student_scores',
        'learner_skill_mastery',
        'tutor_sessions',
        'learner_evidence_ledger',
        'user_voice_preferences',
        'book_chapter_beats',
        'dynamic_ebook_summaries'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NOT NULL THEN
            PERFORM edvidura_apply_tenant_rls(t::regclass);
        END IF;
    END LOOP;
END
$$;
