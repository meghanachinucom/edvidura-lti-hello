# Practice Journey versions (frontend-react)

Feature route: `/practice-journey`  
Branch: `feature/scenario-welding-auto-journey`

| Version | Goal | UI tabs |
|---------|------|---------|
| **v1** | First working loop (welding) | Student, Instructor, Journey |
| **v2** | Help loop + automotive + pretend | + Help plan, Pretend |
| **v3** | Pilot polish | + Pilot (alerts, agreement, map, readiness) |
| **v4+** | Live vendors / hub (later) | + Roadmap |

## Rollback

```bash
git checkout feature/slice-a-quiz
# or revert only the Practice Journey commits on this branch
git log --oneline -- frontend-react/src/routes/_shell.practice-journey.tsx
```

Old `frontend/` is not modified.
