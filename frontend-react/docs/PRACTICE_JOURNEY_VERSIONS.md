# Practice Journey (frontend-react)

Feature route: `/practice-journey`  
Branch: `feature/scenario-welding-auto-journey`

Professional workflow (no version gates in UI):

**Practice → Review → Improve → Progress → Insights → Simulate**

Covers scenario-doc Must loop as client stubs: prerequisites, evidence gates, AI suggestion, instructor decide (per-finding accept/edit/reject), help plan, progression map, readiness (not a certificate), stall/agreement insights, pretend cohort off the live queue.

## Rollback

```bash
git checkout feature/slice-a-quiz
# or revert only the Practice Journey commits on this branch
git log --oneline -- frontend-react/src/routes/_shell.practice-journey.tsx
```

Old `frontend/` is not modified.
