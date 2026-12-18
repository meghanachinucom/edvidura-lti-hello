# Practice Journey (frontend-react)

Feature route: `/practice-journey`  
Branch: `feature/scenario-welding-auto-journey`

## Live App API (welding-first)

Must-loop is no longer client-only stubs. SPA talks to `/api/v1/app/practice-journey/*`:

| Step | Endpoint | Notes |
|------|----------|--------|
| Prerequisites | `POST …/prerequisites` | RLS `practice_learners` |
| Submit | `POST …/submit` | WeldIQ stub evaluate → queue |
| Queue / journey | `GET …/evidence`, `…/queue`, `…/journey` | Tenant RLS |
| Decide | `POST …/decide` (staff) | xAPI + adaptive reinforce plan |
| Readiness | `GET …/readiness` | Snapshot only — not a certificate |

Role split:

- **Learner tabs:** Practice → Improve → Progress  
- **Instructor tabs:** Review → Insights → Simulate (pretend submit is staff-only; live pretend path is welding-first)

Pilot polish: empty states, media preview stub, stall alerts link to DCT micro feed, busy/disabled UX.

## Professional workflow

**Practice → Review → Improve → Progress → Insights → Simulate**

Covers scenario-doc Must loop: prerequisites, evidence gates, AI suggestion-only, instructor decide (per-finding accept/edit/reject), help plan, progression map, readiness (not a certificate), stall/agreement insights, pretend cohort off the live queue.

## Rollback

```bash
git checkout feature/slice-a-quiz
# or revert only the Practice Journey commits on this branch
git log --oneline -- frontend-react/src/routes/_shell.practice-journey.tsx
```

Old `frontend/` is not modified.
