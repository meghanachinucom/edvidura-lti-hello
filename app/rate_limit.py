"""Simple shared rate limiting (memory + shared_cache when available)."""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from threading import Lock

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger("edvidura.ratelimit")

# In-process fallback store is pruned once it tracks more distinct keys than this.
_LOCAL_KEY_CAP = 10_000

# path prefix -> (max_requests, window_seconds)
# Longer prefixes listed before shorter ones so coach/quiz beat /api/v1/.
DEFAULT_LIMITS: list[tuple[str, int, int]] = [
    ("/lti/login", 60, 60),
    ("/lti/launch", 120, 60),
    ("/lti/register", 30, 60),
    ("/onboard", 40, 60),
    ("/sales", 60, 60),
    ("/ops/login", 20, 60),
    # Credential-guessing surfaces on the JSON API (default /api/v1/ cap is too loose).
    ("/api/v1/ops/login", 10, 60),
    ("/api/v1/auth/exchange", 20, 60),
    ("/api/v1/auth/demo-launch", 20, 60),
    ("/auth/login", 30, 60),
    ("/auth/callback", 30, 60),
    ("/admin/", 60, 60),
    ("/dev/", 30, 60),
    ("/learn/coach", 40, 60),  # LLM cost / abuse
    ("/quiz/submit", 30, 60),
    ("/quiz", 60, 60),
    ("/api/v1/app/coach", 40, 60),
    ("/api/v1/app/quiz", 60, 60),
    ("/api/v1/app/labs/", 30, 60),
    ("/api/v1/app/audit-pro", 40, 60),
    ("/api/v1/app/iq-review", 40, 60),
    ("/api/v1/app/document-search", 40, 60),
    ("/api/v1/app/airgap-pack", 20, 60),
    ("/api/v1/app/xr/", 60, 60),
    ("/api/v1/app/workforce/", 60, 60),
    ("/api/v1/sme/", 30, 60),
    ("/api/v1/app/", 120, 60),
    ("/webhooks/etims", 40, 60),
    ("/api/v1/", 60, 60),
]


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        *,
        enabled: bool = True,
        limits: list[tuple[str, int, int]] | None = None,
        cache=None,
    ):
        super().__init__(app)
        self.enabled = enabled
        self.limits = limits or DEFAULT_LIMITS
        # Optional injected cache (tests). None → prefer process LAUNCH_CACHE.
        self._cache = cache
        self._local: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def _match(self, path: str) -> tuple[int, int] | None:
        for prefix, max_req, window in self.limits:
            if path == prefix or path.startswith(prefix):
                return max_req, window
        return None

    def _client_key(self, request: Request, prefix: str) -> str:
        # Prefer the TCP peer (proxy). Do not trust the left-most XFF hop —
        # clients can rotate it to bypass limits. If XFF is present (edge
        # proxy), use the right-most hop (closest to us).
        peer = request.client.host if request.client else ""
        fwd = request.headers.get("x-forwarded-for") or ""
        hops = [h.strip() for h in fwd.split(",") if h.strip()]
        ip = (hops[-1] if hops else "") or peer or "unknown"
        return f"rl:{prefix}:{ip}"

    async def dispatch(self, request: Request, call_next) -> Response:
        if not self.enabled:
            return await call_next(request)
        path = request.url.path
        matched = None
        matched_prefix = ""
        for prefix, max_req, window in self.limits:
            if path == prefix or path.startswith(prefix):
                matched = (max_req, window)
                matched_prefix = prefix
                break
        if not matched:
            return await call_next(request)

        max_req, window = matched
        key = self._client_key(request, matched_prefix)
        now = time.time()
        allowed = self._allow(key, max_req, window, now)
        if not allowed:
            logger.warning("rate_limit path=%s key=%s", path, key)
            return JSONResponse(
                {"ok": False, "error": "Rate limit exceeded. Try again shortly."},
                status_code=429,
                headers={"Retry-After": str(window)},
            )
        return await call_next(request)

    def _backend(self):
        if self._cache is not None:
            return self._cache
        try:
            from app.launch_cache import LAUNCH_CACHE

            return LAUNCH_CACHE
        except Exception:  # noqa: BLE001
            return None

    def _allow(self, key: str, max_req: int, window: int, now: float) -> bool:
        backend = self._backend()
        if backend is not None:
            try:
                raw = backend.get(key)
                stamps: list[float]
                if isinstance(raw, list):
                    stamps = [float(x) for x in raw]
                else:
                    stamps = []
                stamps = [t for t in stamps if now - t < window]
                if len(stamps) >= max_req:
                    backend.set(key, stamps, exp=window)
                    return False
                stamps.append(now)
                backend.set(key, stamps, exp=window)
                return True
            except Exception:  # noqa: BLE001
                pass

        with self._lock:
            if len(self._local) > _LOCAL_KEY_CAP:
                self._prune_local(now)
            stamps = [t for t in self._local[key] if now - t < window]
            if len(stamps) >= max_req:
                self._local[key] = stamps
                return False
            stamps.append(now)
            self._local[key] = stamps
            return True

    def _prune_local(self, now: float) -> None:
        """Bound in-process memory: drop keys idle for longer than any window."""
        horizon = max(w for _, _, w in self.limits)
        for k in [k for k, v in self._local.items() if not v or now - v[-1] >= horizon]:
            del self._local[k]
