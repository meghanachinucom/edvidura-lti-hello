"""Read-only frontend↔backend integration smoke against the isolated Safe Demo.

Exercises the same contract the React SPA uses (demo-launch → one-time code →
POST /api/v1/auth/exchange → bearer token) and checks the authz boundaries.

Never sends ADMIN_API_KEY / DEMO_ACCESS_CODE and never prints tokens. Read-only
unless ``--with-writes`` is passed, which submits one practice quiz attempt as
the synthetic demo learner (practice attempts send no LMS grade).
Refuses to run against anything that is not the Safe Demo host unless
``--allow-host`` is passed explicitly (e.g. a local backend).

Usage:
    python scripts/smoke_safe_demo_integration.py
    python scripts/smoke_safe_demo_integration.py --with-writes
    python scripts/smoke_safe_demo_integration.py --base http://127.0.0.1:5173 --allow-host
"""

from __future__ import annotations

import argparse
import sys
import uuid
from urllib.parse import parse_qs, urlparse

import httpx

SAFE_DEMO = "https://edvidura-demo-app-production.up.railway.app"
_results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    _results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def launch(client: httpx.Client, persona: str) -> dict | None:
    r = client.get("/api/v1/auth/demo-launch", params={"persona": persona}, follow_redirects=False)
    if r.status_code != 302:
        check(f"{persona}: demo-launch redirects with code", False, f"HTTP {r.status_code}")
        return None
    loc = r.headers.get("location", "")
    code = (parse_qs(urlparse(loc).query).get("code") or [""])[0]
    check(f"{persona}: demo-launch redirects with code", bool(code), urlparse(loc).path)
    ex = client.post("/api/v1/auth/exchange", json={"code": code})
    body = ex.json() if ex.headers.get("content-type", "").startswith("application/json") else {}
    data = (body or {}).get("data") or {}
    ok = ex.status_code == 200 and bool(data.get("token"))
    check(f"{persona}: exchange returns bearer token", ok, f"HTTP {ex.status_code}")
    replay = client.post("/api/v1/auth/exchange", json={"code": code})
    check(f"{persona}: exchange code is single-use", replay.status_code == 401, f"HTTP {replay.status_code}")
    return data if ok else None


def _first_choice(choice: object) -> str:
    if isinstance(choice, (list, tuple)) and choice:
        return str(choice[0])
    if isinstance(choice, dict):
        return str(choice.get("key") or choice.get("id") or "")
    return str(choice)


def learner_workflows(c: httpx.Client, persona: str, *, with_writes: bool) -> None:
    """Quiz, manual reader, coach and Live Mode contracts the SPA depends on."""
    want_instr = persona == "instructor"

    qz = c.get("/api/v1/app/quiz", params={"practice": 1})
    qd = (qz.json() or {}).get("data") or {} if qz.status_code == 200 else {}
    questions = qd.get("questions") or []
    check(f"{persona}: practice quiz 200 with questions", qz.status_code == 200 and bool(questions),
          f"HTTP {qz.status_code} questions={len(questions)}")
    check(f"{persona}: quiz payload hides answer keys",
          all("answer" not in q and "correct" not in q for q in questions))

    if with_writes and not want_instr and questions:
        answers = {str(q["id"]): _first_choice((q.get("choices") or [""])[0]) for q in questions if q.get("choices")}
        sub = c.post("/api/v1/app/quiz/submit", json={"answers": answers, "practice": True})
        sd = (sub.json() or {}).get("data") or {} if sub.status_code in (200, 201) else {}
        attempt_id = str(sd.get("attempt_id") or "")
        check("learner: practice quiz submit graded server-side",
              sub.status_code in (200, 201) and bool(attempt_id) and "score" in sd,
              f"HTTP {sub.status_code} score={sd.get('score')}/{sd.get('max_score')}")
        at = c.get("/api/v1/app/attempts")
        rows = ((at.json() or {}).get("data") or {}).get("attempts") or [] if at.status_code == 200 else []
        check("learner: submitted attempt visible in /attempts",
              any(attempt_id and attempt_id in str(r) for r in rows), f"HTTP {at.status_code} rows={len(rows)}")
    else:
        at = c.get("/api/v1/app/attempts")
        check(f"{persona}: /attempts 200", at.status_code == 200, f"HTTP {at.status_code}")

    mans = c.get("/api/v1/app/manuals")
    items = ((mans.json() or {}).get("data") or {}).get("manuals") or [] if mans.status_code == 200 else []
    check(f"{persona}: manuals list 200", mans.status_code == 200, f"HTTP {mans.status_code} manuals={len(items)}")
    if items:
        mid = items[0]["id"]
        md = c.get(f"/api/v1/app/manuals/{mid}")
        check(f"{persona}: manual reader detail 200", md.status_code == 200, f"HTTP {md.status_code}")
    foreign = c.get(f"/api/v1/app/manuals/{uuid.uuid4()}")
    check(f"{persona}: unknown manual id not readable", foreign.status_code in (403, 404), f"HTTP {foreign.status_code}")
    forged = c.get(f"/read/manuals/{uuid.uuid4()}", params={"tid": str(uuid.uuid4()), "v": 1, "sig": "0" * 64})
    check(f"{persona}: standalone EPUB reader rejects forged signature", forged.status_code in (403, 404),
          f"HTTP {forged.status_code}")

    coach = c.post("/api/v1/app/coach", json={"question": "What is a variable?", "mode": "socratic"})
    check(f"{persona}: coach endpoint answers (Live Mode fallback path)", coach.status_code == 200,
          f"HTTP {coach.status_code}")
    live = c.get("/api/v1/app/live/config")
    check(f"{persona}: /live/config absent on ce64da4 → Live Mode uses browser fallback", live.status_code == 404,
          f"HTTP {live.status_code}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=SAFE_DEMO)
    ap.add_argument("--allow-host", action="store_true")
    ap.add_argument("--with-writes", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    if base != SAFE_DEMO and not args.allow_host:
        print(f"Refusing non-Safe-Demo host {base!r} without --allow-host", file=sys.stderr)
        return 2

    # Fresh cookie-less clients per persona so only the bearer token authenticates.
    with httpx.Client(base_url=base, timeout=30) as anon:
        h = anon.get("/health")
        check("health 200", h.status_code == 200, f"HTTP {h.status_code}")

        s = anon.get("/api/v1/app/session")
        check("unauthenticated session → 401", s.status_code == 401, f"HTTP {s.status_code}")
        hm = anon.get("/api/v1/app/home")
        check("unauthenticated home → 401", hm.status_code == 401, f"HTTP {hm.status_code}")

        bad = anon.post("/api/v1/auth/exchange", json={"code": "x" * 32})
        check("invalid exchange code → 401", bad.status_code == 401, f"HTTP {bad.status_code}")

        adm = anon.get("/admin/tenants")
        check("/admin/tenants without key → 401/403", adm.status_code in (401, 403), f"HTTP {adm.status_code}")

        priv = anon.get("/api/v1/auth/demo-launch", params={"persona": "admin"}, follow_redirects=False)
        check("GET demo-launch persona=admin → 404", priv.status_code == 404, f"HTTP {priv.status_code}")
        privp = anon.post("/api/v1/auth/demo-launch", json={"persona": "admin"}, follow_redirects=False)
        check("POST demo-launch admin without code → 404", privp.status_code == 404, f"HTTP {privp.status_code}")

        cors = anon.options(
            "/api/v1/app/session",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
        acao = cors.headers.get("access-control-allow-origin", "")
        check("CORS does not allow foreign origin", acao not in ("*", "https://evil.example"), acao or "no ACAO")

    tenants: dict[str, str] = {}
    for persona in ("learner", "instructor"):
        with httpx.Client(base_url=base, timeout=30) as c:
            data = launch(c, persona)
            if not data:
                continue
        token = data["token"]
        tenants[persona] = str(data.get("tenant_id") or "")
        with httpx.Client(base_url=base, timeout=30, headers={"Authorization": f"Bearer {token}"}) as c:
            sess = c.get("/api/v1/app/session")
            sd = (sess.json() or {}).get("data") or {} if sess.status_code == 200 else {}
            check(f"{persona}: session 200 via bearer", sess.status_code == 200, f"HTTP {sess.status_code}")
            want_instr = persona == "instructor"
            check(
                f"{persona}: role flags correct",
                bool(sd.get("is_instructor")) == want_instr and not sd.get("is_school_admin"),
                f"is_instructor={sd.get('is_instructor')} is_school_admin={sd.get('is_school_admin')}",
            )
            home = c.get("/api/v1/app/home")
            check(f"{persona}: home 200 (real data, no mock)", home.status_code == 200, f"HTTP {home.status_code}")

            spoof_tid = str(uuid.uuid4())
            sp = c.get(
                "/api/v1/app/session",
                params={"tenant_id": spoof_tid},
                headers={"X-Tenant-ID": spoof_tid, "X-EdVidura-Tenant": spoof_tid},
            )
            spd = (sp.json() or {}).get("data") or {} if sp.status_code == 200 else {}
            check(
                f"{persona}: spoofed tenant header/query ignored",
                sp.status_code == 200 and str(spd.get("tenant_id") or "") == tenants[persona],
                "tenant unchanged" if str(spd.get("tenant_id") or "") == tenants[persona] else "TENANT CHANGED",
            )

            for path in ("/api/v1/app/analytics", "/api/v1/app/classes", "/api/v1/app/teacher/dashboard"):
                r = c.get(path)
                if want_instr:
                    check(f"instructor: {path} allowed", r.status_code == 200, f"HTTP {r.status_code}")
                else:
                    check(f"learner: {path} → 403", r.status_code == 403, f"HTTP {r.status_code}")

            if want_instr:
                foreign = c.get(f"/api/v1/app/classes/{uuid.uuid4()}")
                check(
                    "instructor: unknown/foreign class id not readable",
                    foreign.status_code in (403, 404, 422),
                    f"HTTP {foreign.status_code}",
                )
                adm = c.get("/admin/tenants")
                check("instructor bearer cannot reach /admin/tenants", adm.status_code in (401, 403), f"HTTP {adm.status_code}")

            learner_workflows(c, persona, with_writes=args.with_writes)

            out = c.post("/api/v1/auth/logout")
            check(f"{persona}: bearer logout accepted", out.status_code in (200, 204, 302), f"HTTP {out.status_code}")
            after = c.get("/api/v1/app/session")
            check(f"{persona}: bearer rejected after logout", after.status_code == 401, f"HTTP {after.status_code}")

    if len(tenants) == 2:
        check("learner+instructor bound to same synthetic demo tenant", tenants["learner"] == tenants["instructor"])

    failed = [n for n, ok, _ in _results if not ok]
    print(f"\n{len(_results) - len(failed)}/{len(_results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
