-- Phase 2.6 Group 5 — Durability closure for remaining process-local stores.
-- Additive. Does not rewrite historical migrations.
--
-- Covers:
--   - translation_cache grants / index confirmation (BF-13, content-addressed)
--   - papermorph_jobs durable studio job status (multi-instance)
--
-- translation_cache has no tenant_id by design (source_hash + locale).
-- papermorph_jobs is platform studio workflow state (slug-keyed, not tenant PII).
--
-- Rollback (manual):
--   DROP TABLE IF EXISTS papermorph_jobs;
--   (translation_cache remains — do not drop.)
--
-- Apply: python scripts/apply_migrations.py

-- ---------------------------------------------------------------------------
-- Translation cache: ensure app role can use content-addressed table
-- ---------------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE, DELETE ON translation_cache TO edvidura_app;

CREATE UNIQUE INDEX IF NOT EXISTS uq_translation_cache_hash_locale
    ON translation_cache (source_hash, target_locale);

-- ---------------------------------------------------------------------------
-- Papermorph studio job status (survives restart / multi-worker)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS papermorph_jobs (
    slug VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) NOT NULL DEFAULT 'idle',
    error TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON papermorph_jobs TO edvidura_app;

CREATE INDEX IF NOT EXISTS idx_papermorph_jobs_updated
    ON papermorph_jobs (updated_at DESC);

-- No FORCE RLS: not tenant-owned learner/business rows (slug studio workflow).
-- Documented in Group 5 closure report.
