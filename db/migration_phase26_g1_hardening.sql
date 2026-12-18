-- Phase 2.6 Group 1.1 — Firehose event idempotency + ordering hardening.
-- Additive. Does not rewrite historical migrations.
--
-- Event contract:
--   * event_id is the logical event identity within a tenant.
--   * UNIQUE (tenant_id, event_id) enforced.
--   * Duplicate ingest with the same (tenant_id, event_id) is idempotent
--     (application uses ON CONFLICT DO NOTHING / return existing).
--   * Stream ordering: ingested_at DESC, event_id DESC (deterministic).
--
-- Safety:
--   * Refuses to create the unique index if duplicate (tenant_id, event_id) rows exist.
--   * Does not delete or merge historical duplicates.
--
-- Rollback:
--   DROP INDEX IF EXISTS uq_raw_event_stream_tenant_event_id;
--
-- Apply: python scripts/apply_migrations.py

DO $$
DECLARE
    dup_groups bigint;
    null_ids bigint;
BEGIN
    IF to_regclass('public.raw_event_stream') IS NULL THEN
        RAISE NOTICE 'raw_event_stream missing — skip Group 1.1 firehose hardening';
        RETURN;
    END IF;

    SELECT count(*) INTO null_ids
    FROM raw_event_stream
    WHERE event_id IS NULL OR btrim(event_id) = '';

    IF null_ids > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G1.1: % raw_event_stream row(s) have NULL/empty event_id — backfill before unique index',
            null_ids;
    END IF;

    SELECT count(*) INTO dup_groups
    FROM (
        SELECT tenant_id, event_id
        FROM raw_event_stream
        GROUP BY tenant_id, event_id
        HAVING count(*) > 1
    ) d;

    IF dup_groups > 0 THEN
        RAISE EXCEPTION
            'Phase 2.6 G1.1: % duplicate (tenant_id, event_id) group(s) in raw_event_stream — refuse silent merge; reconcile manually then re-run',
            dup_groups;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_raw_event_stream_tenant_event_id
    ON raw_event_stream (tenant_id, event_id);

-- Deterministic stream scans (tenant RLS already scopes rows).
CREATE INDEX IF NOT EXISTS idx_raw_event_stream_tenant_ingested_event
    ON raw_event_stream (tenant_id, ingested_at DESC, event_id DESC);

-- Re-assert FORCE RLS + canonical policy (idempotent; does not weaken Phase 2.5).
DO $$
BEGIN
    IF to_regclass('public.raw_event_stream') IS NOT NULL
       AND EXISTS (
           SELECT 1 FROM pg_proc WHERE proname = 'edvidura_apply_tenant_rls'
       ) THEN
        PERFORM edvidura_apply_tenant_rls('raw_event_stream'::regclass);
    END IF;
END
$$;
