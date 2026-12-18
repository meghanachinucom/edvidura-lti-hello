# Practice Journey versions

Rollback: stay on `feature/scenario-welding-auto-journey` and `git revert` / checkout prior commits.

| Version | Goal | Includes |
|---------|------|----------|
| **v1** | First working loop | Seed tasks, prerequisites, submit evidence, AI suggestion stub, instructor queue + decide, journey record, surface-check / safety rules |
| **v2** | Help loop | Reinforce plan (micro-video → VR → bench), **skip VR**, record activity results, pretend students (separate from live queue) |
| **v3** | Pilot polish | Stall alerts, AI–instructor agreement snapshot, clearer readiness report, finding→content map visible in UI |
| **v4** | App API live (main SPA) | RLS `practice_*` tables, submit→evaluate→decide on `/api/v1/app/practice-journey/*`, learner/instructor tab split, xAPI + adaptive reinforce hooks, welding-first catalog |

Canonical product UI is `frontend-react` `/practice-journey` (not this standalone). External vendors (real WeldIQ / Real Skill / VR) stay stubbed until sample results are confirmed.
