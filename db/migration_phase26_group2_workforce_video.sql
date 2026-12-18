-- Phase 2.6 Group 2 — Durable apprenticeship / transfer / video cue persistence.
-- Additive. Does not rewrite historical migrations.
--
-- Safety:
--   * Refuses unique indexes when ambiguous duplicates exist.
--   * Does not delete or merge historical records.
--
-- Rollback (manual):
--   DROP INDEX IF EXISTS uq_sim_transfer_tenant_key;
--   DROP INDEX IF EXISTS idx_sim_transfer_student;
--   DROP INDEX IF EXISTS uq_video_cues_tenant_video_ts;
--   DROP INDEX IF EXISTS uq_apprenticeship_tenant_filing_nn;
--   ALTER TABLE sim_to_real_transfers DROP COLUMN IF EXISTS transfer_key;
--   (RLS policies remain from Phase 2.5 — do not drop.)
--
-- Apply: python scripts/apply_migrations.py

-- ---------------------------------------------------------------------------
-- Transfer ledger: API-facing transfer_key (UUID PK remains)
-- ---------------------------------------------------------------------------
ALTER TABLE sim_to_real_transfers
    ADD COLUMN IF NOT EXISTS transfer_key VARCHAR(128);

UPDATE sim_to_real_transfers
SET transfer_key = COALESCE(NULLIF(btrim(transfer_key), ''), id::text)
WHERE transfer_key IS NULL OR btrim(transfer_key) = '';

DO $$
DECLARE
    dup_groups bigint;
    null_keys bigint;
BEGIN
    IF to_regclass('public.sim_to_real_transfers') IS NULL THEN
        RETURN;
    END IF;

    SELECT count(*) INTO null_keys
    FROM sim_to_real_transfers
    WHERE transfer_key IS NULL OR btrim(transfer_key) = '';

    IF null_keys > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G2: % sim_to_real_transfers row(s) missing transfer_key — backfill before unique index',
            null_keys;
    END IF;

    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, transfer_key
        FROM sim_to_real_transfers
        GROUP BY tenant_id, transfer_key
        HAVING count(*) > 1
    ) d;

    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G2: % duplicate (tenant_id, transfer_key) group(s) — refuse silent merge; reconcile manually',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_sim_transfer_tenant_key
    ON sim_to_real_transfers (tenant_id, transfer_key);

CREATE INDEX IF NOT EXISTS idx_sim_transfer_student
    ON sim_to_real_transfers (tenant_id, COALESCE(student_id, user_id));

-- ---------------------------------------------------------------------------
-- Apprenticeship: non-null filing_id uniqueness (after backfill)
-- ---------------------------------------------------------------------------
UPDATE apprenticeship_filing_records
SET filing_id = COALESCE(NULLIF(btrim(filing_id), ''), id::text),
    apprentice_id = COALESCE(NULLIF(btrim(apprentice_id), ''), student_id)
WHERE filing_id IS NULL OR btrim(filing_id) = ''
   OR apprentice_id IS NULL OR btrim(apprentice_id) = '';

DO $$
DECLARE
    null_ids bigint;
    dup_groups bigint;
BEGIN
    IF to_regclass('public.apprenticeship_filing_records') IS NULL THEN
        RETURN;
    END IF;

    SELECT count(*) INTO null_ids
    FROM apprenticeship_filing_records
    WHERE filing_id IS NULL OR btrim(filing_id) = '';

    IF null_ids > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G2: % apprenticeship rows missing filing_id — backfill before unique index',
            null_ids;
    END IF;

    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, filing_id
        FROM apprenticeship_filing_records
        GROUP BY tenant_id, filing_id
        HAVING count(*) > 1
    ) d;

    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G2: % duplicate (tenant_id, filing_id) group(s) — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

-- Stronger uniqueness (non-partial). Keep older partial index if present.
CREATE UNIQUE INDEX IF NOT EXISTS uq_apprenticeship_tenant_filing_nn
    ON apprenticeship_filing_records (tenant_id, filing_id);

CREATE INDEX IF NOT EXISTS idx_apprenticeship_tenant_apprentice
    ON apprenticeship_filing_records (tenant_id, COALESCE(apprentice_id, student_id));

-- ---------------------------------------------------------------------------
-- Video cue points: tenant-scoped natural key
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    dup_groups bigint;
BEGIN
    IF to_regclass('public.video_cue_points') IS NULL THEN
        RETURN;
    END IF;

    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, video_id, timestamp_seconds
        FROM video_cue_points
        GROUP BY tenant_id, video_id, timestamp_seconds
        HAVING count(*) > 1
    ) d;

    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G2: % duplicate (tenant_id, video_id, timestamp_seconds) group(s) in video_cue_points — refuse silent merge',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_video_cues_tenant_video_ts
    ON video_cue_points (tenant_id, video_id, timestamp_seconds);

-- ---------------------------------------------------------------------------
-- Re-assert FORCE RLS + canonical tenant policy (idempotent)
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t text;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_proc WHERE proname = 'edvidura_apply_tenant_rls'
    ) THEN
        RAISE NOTICE 'edvidura_apply_tenant_rls missing — skip RLS re-assert';
        RETURN;
    END IF;

    FOREACH t IN ARRAY ARRAY[
        'apprenticeship_filing_records',
        'sim_to_real_transfers',
        'video_cue_points'
    ]
    LOOP
        IF to_regclass(format('public.%s', t)) IS NOT NULL THEN
            PERFORM edvidura_apply_tenant_rls(t::regclass);
        END IF;
    END LOOP;
END
$$;
