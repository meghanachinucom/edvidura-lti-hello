"""Load environment settings for EdVidura."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
# Prefer process env (Railway / CI) over local .env defaults.
load_dotenv(ROOT / ".env", override=False)


# Values that explicitly opt in to dev-grade behaviour. Anything else is treated as
# production (see get_settings). Public ``demo`` is production-like (strong secrets,
# no ephemeral BF) — see ``is_production_like``.
_DEV_ENVIRONMENTS = frozenset(
    {"development", "dev", "local", "test", "testing", "ci"}
)


@dataclass(frozen=True)
class Settings:
    app_base_url: str
    session_secret: str
    private_key_path: Path
    database_url: str
    admin_api_key: str
    # development | staging | production
    environment: str
    # Optional LRS (Learning Record Store). Empty endpoint = local store only.
    xapi_lrs_endpoint: str
    xapi_lrs_key: str
    xapi_lrs_secret: str
    # yet | generic | auto — Yet Analytics SQL LRS uses /xapi/statements
    xapi_lrs_provider: str = "auto"
    xapi_actor_homepage: str = "http://localhost:8085"
    # Inline PEM for Railway (takes precedence over file when set).
    private_key_pem_env: str = ""
    # AI assessment (optional). Local heuristic works when disabled / no key.
    ai_enabled: bool = False
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-4-5-20251001"
    # E04: auto | openai | anthropic | local_http
    ai_provider: str = "auto"
    ai_force_local: bool = False
    local_ai_base_url: str = ""
    local_ai_api_key: str = ""
    local_ai_model: str = "local-model"
    # D17: cross-org webhook drain for EVENT_ENVELOPE_V1 outbox.
    event_pipeline_enabled: bool = False
    event_webhook_url: str = ""
    event_webhook_secret: str = ""
    # SME R-13 public query API (falls back to ADMIN_API_KEY when empty).
    sme_public_api_key: str = ""
    # DCT F-6 ETIMS inbound document refresh webhook HMAC secret.
    etims_webhook_secret: str = ""
    # Keycloak ops identity (optional). When disabled, X-Admin-Key still works.
    keycloak_enabled: bool = False
    keycloak_url: str = ""
    keycloak_realm: str = "edvidura"
    keycloak_client_id: str = "edvidura-api"
    keycloak_client_secret: str = ""
    # Metabase BI URL (optional link from teacher analytics).
    metabase_url: str = ""
    # Static embed signing (optional). When set with dashboard id → iframe.
    metabase_secret_key: str = ""
    metabase_embed_dashboard_id: int = 0
    # Phase 6 ops
    rate_limit_enabled: bool = True
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 0.0
    # HMAC key for sealed grade receipts (falls back to session_secret).
    receipt_signing_key: str = ""
    # Dedicated secret for verifiable credential digests (no hardcoded salt).
    # Production/staging must set this (or RECEIPT_SIGNING_KEY). Rotation
    # invalidates previously minted signature digests — re-mint after change.
    credential_signing_secret: str = ""
    # D01: if true, coach may persist turns later; default false = stateless.
    coach_store_turns: bool = False
    # PeBL Discussion-style: include full message text in xAPI (default off).
    coach_xapi_full_text: bool = False
    # Access level recorded on coach statements (PeBL discussion field).
    coach_xapi_access_level: str = "class"
    # TypeSafe Jev (System One) — optional decision layer beside LLMs.
    jev_enabled: bool = False
    typesafe_api_key: str = ""
    jev_model: str = "jev-latest"
    jev_min_confidence: float = 0.55
    # When configured, let Jev skip remote LLM for cheap local paths.
    jev_route_llm: bool = True
    # Phase A Ask Vidura — default on; set COACH_*=0 to disable a slice.
    coach_shortcuts_enabled: bool = True
    coach_clarify_enabled: bool = True
    coach_integrity_enabled: bool = True
    coach_flashcards_enabled: bool = True
    coach_feedback_enabled: bool = True
    # Ghost coach: when true, graded quiz cannot bypass with force=1 (practice still ok).
    ghost_coach_hard_gate: bool = True
    # Air-gap SKU: refuse cloud AI/Jev/Sentry keys at boot when set.
    airgap: bool = False
    # Local SPA origin (Vite). Used for /dev/client-launch?spa=1 redirects + CORS.
    frontend_origin: str = ""

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_demo(self) -> bool:
        """Isolated public demo SKU (not production certification)."""
        return self.environment == "demo"

    @property
    def is_production_like(self) -> bool:
        # ``demo`` is intentionally production-like for secrets, RLS, and ephemeral BF.
        return self.environment in {"production", "staging", "demo"}

    @property
    def private_key_pem(self) -> str:
        if self.private_key_pem_env.strip():
            return self.private_key_pem_env.strip().replace("\\n", "\n")
        return self.private_key_path.read_text(encoding="utf-8")

    @property
    def has_private_key(self) -> bool:
        if self.private_key_pem_env.strip():
            return True
        return self.private_key_path.exists()


def _safe_int(raw: str | None, default: int = 0) -> int:
    try:
        return int((raw or "").strip() or default)
    except ValueError:
        return default


def _safe_float(raw: str | None, default: float = 0.0) -> float:
    try:
        v = float((raw or "").strip() or default)
    except ValueError:
        return default
    return max(0.0, min(1.0, v))


def get_settings() -> Settings:
    db_url = os.getenv("DATABASE_URL", "").strip()
    cloud_url = os.getenv("POSTGRES_URL_NON_POOLING") or os.getenv("POSTGRES_URL")
    if (not db_url or "127.0.0.1" in db_url or "localhost" in db_url) and cloud_url:
        database_url = cloud_url.strip()
    else:
        database_url = db_url or "postgresql://edvidura_app:edvidura_app@127.0.0.1:5433/edvidura"
    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url[len("postgres://") :]

    env_raw = os.getenv("ENVIRONMENT", "development").strip().lower() or "development"
    if env_raw in {"prod", "production"}:
        environment = "production"
    elif env_raw in {"stage", "staging"}:
        environment = "staging"
    elif env_raw == "demo":
        # Controlled public demo: strong secrets + no process-local BF fallbacks.
        environment = "demo"
    elif env_raw in _DEV_ENVIRONMENTS:
        environment = "development"
    else:
        # Fail closed: a typo (e.g. "prodution") must not silently enable dev-grade
        # guards (demo-launch, ?token= auth, weak secrets) on a live deploy.
        environment = "production"

    rate_raw = os.getenv("RATE_LIMIT_ENABLED", "1").strip().lower()
    rate_limit_enabled = rate_raw not in {"0", "false", "no", "off"}

    try:
        traces = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0") or "0")
    except ValueError:
        traces = 0.0

    app_base_url = os.getenv("APP_BASE_URL")
    if not app_base_url:
        vercel_url = os.getenv("VERCEL_PROJECT_PRODUCTION_URL") or os.getenv("VERCEL_URL")
        if vercel_url:
            app_base_url = f"https://{vercel_url}"
        else:
            app_base_url = "http://localhost:8000"
    app_base_url = app_base_url.rstrip("/")

    return Settings(
        app_base_url=app_base_url,
        session_secret=os.getenv("SESSION_SECRET", "dev-only-change-me"),
        private_key_path=ROOT
        / os.getenv("LTI_PRIVATE_KEY_PATH", "keys/private.key"),
        database_url=database_url,
        admin_api_key=os.getenv("ADMIN_API_KEY", "dev-admin-change-me").strip(),
        environment=environment,
        xapi_lrs_endpoint=os.getenv("XAPI_LRS_ENDPOINT", "").strip(),
        xapi_lrs_key=os.getenv("XAPI_LRS_KEY", "").strip(),
        xapi_lrs_secret=os.getenv("XAPI_LRS_SECRET", "").strip(),
        xapi_lrs_provider=(
            os.getenv("XAPI_LRS_PROVIDER", "auto").strip().lower() or "auto"
        ),
        xapi_actor_homepage=os.getenv(
            "XAPI_ACTOR_HOMEPAGE", "http://localhost:8085"
        ).rstrip("/"),
        private_key_pem_env=os.getenv("LTI_PRIVATE_KEY_PEM", ""),
        ai_enabled=os.getenv("AI_ENABLED", "").strip().lower()
        in {"1", "true", "yes", "on"},
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        or "gpt-4o-mini",
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=os.getenv(
            "ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"
        ).strip()
        or "claude-haiku-4-5-20251001",
        ai_provider=(
            os.getenv("AI_PROVIDER", "auto").strip().lower() or "auto"
        ),
        ai_force_local=os.getenv("AI_FORCE_LOCAL", "").strip().lower()
        in {"1", "true", "yes", "on"},
        local_ai_base_url=os.getenv("LOCAL_AI_BASE_URL", "").strip().rstrip(
            "/"
        ),
        local_ai_api_key=os.getenv("LOCAL_AI_API_KEY", "").strip(),
        local_ai_model=os.getenv("LOCAL_AI_MODEL", "local-model").strip()
        or "local-model",
        event_pipeline_enabled=os.getenv("EVENT_PIPELINE_ENABLED", "")
        .strip()
        .lower()
        in {"1", "true", "yes", "on"},
        event_webhook_url=os.getenv("EVENT_WEBHOOK_URL", "").strip(),
        event_webhook_secret=os.getenv("EVENT_WEBHOOK_SECRET", "").strip(),
        sme_public_api_key=os.getenv("SME_PUBLIC_API_KEY", "").strip(),
        etims_webhook_secret=os.getenv("ETIMS_WEBHOOK_SECRET", "").strip(),
        keycloak_enabled=os.getenv("KEYCLOAK_ENABLED", "").strip().lower()
        in {"1", "true", "yes", "on"},
        keycloak_url=os.getenv("KEYCLOAK_URL", "http://localhost:8087").rstrip(
            "/"
        ),
        keycloak_realm=os.getenv("KEYCLOAK_REALM", "edvidura").strip()
        or "edvidura",
        keycloak_client_id=os.getenv("KEYCLOAK_CLIENT_ID", "edvidura-api").strip()
        or "edvidura-api",
        keycloak_client_secret=os.getenv(
            "KEYCLOAK_CLIENT_SECRET", "edvidura-api-dev-secret"
        ).strip(),
        metabase_url=os.getenv("METABASE_URL", "").rstrip("/"),
        metabase_secret_key=os.getenv("METABASE_SECRET_KEY", "").strip(),
        metabase_embed_dashboard_id=_safe_int(
            os.getenv("METABASE_EMBED_DASHBOARD_ID", "0"), 0
        ),
        rate_limit_enabled=rate_limit_enabled,
        sentry_dsn=os.getenv("SENTRY_DSN", "").strip(),
        sentry_traces_sample_rate=max(0.0, min(1.0, traces)),
        receipt_signing_key=os.getenv("RECEIPT_SIGNING_KEY", "").strip(),
        credential_signing_secret=os.getenv(
            "CREDENTIAL_SIGNING_SECRET", ""
        ).strip(),
        coach_store_turns=os.getenv("COACH_STORE_TURNS", "").strip().lower()
        in {"1", "true", "yes", "on"},
        # PeBL Discussion default: capture message text (set COACH_XAPI_FULL_TEXT=0 to opt out)
        coach_xapi_full_text=(
            True
            if not os.getenv("COACH_XAPI_FULL_TEXT", "").strip()
            else os.getenv("COACH_XAPI_FULL_TEXT", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        coach_xapi_access_level=(
            os.getenv("COACH_XAPI_ACCESS_LEVEL", "class").strip() or "class"
        ),
        jev_enabled=os.getenv("JEV_ENABLED", "").strip().lower()
        in {"1", "true", "yes", "on"},
        typesafe_api_key=os.getenv("TYPESAFE_API_KEY", "").strip(),
        jev_model=(os.getenv("JEV_MODEL", "jev-latest").strip() or "jev-latest"),
        jev_min_confidence=_safe_float(
            os.getenv("JEV_MIN_CONFIDENCE", "0.55"), 0.55
        ),
        jev_route_llm=(
            True
            if not os.getenv("JEV_ROUTE_LLM", "").strip()
            else os.getenv("JEV_ROUTE_LLM", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        coach_shortcuts_enabled=(
            True
            if not os.getenv("COACH_SHORTCUTS_ENABLED", "").strip()
            else os.getenv("COACH_SHORTCUTS_ENABLED", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        coach_clarify_enabled=(
            True
            if not os.getenv("COACH_CLARIFY_ENABLED", "").strip()
            else os.getenv("COACH_CLARIFY_ENABLED", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        coach_integrity_enabled=(
            True
            if not os.getenv("COACH_INTEGRITY_ENABLED", "").strip()
            else os.getenv("COACH_INTEGRITY_ENABLED", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        coach_flashcards_enabled=(
            True
            if not os.getenv("COACH_FLASHCARDS_ENABLED", "").strip()
            else os.getenv("COACH_FLASHCARDS_ENABLED", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        coach_feedback_enabled=(
            True
            if not os.getenv("COACH_FEEDBACK_ENABLED", "").strip()
            else os.getenv("COACH_FEEDBACK_ENABLED", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        ghost_coach_hard_gate=(
            True
            if not os.getenv("GHOST_COACH_HARD_GATE", "").strip()
            else os.getenv("GHOST_COACH_HARD_GATE", "").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        airgap=os.getenv("AIRGAP", "").strip().lower()
        in {"1", "true", "yes", "on"},
        frontend_origin=os.getenv(
            "FRONTEND_ORIGIN", "http://127.0.0.1:3000"
        ).strip().rstrip("/"),
    )
