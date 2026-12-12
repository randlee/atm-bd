# lead
Plan the phase as a DAG of sprints (GRAPH.md). Create each sprint's parent bead, then pour its dev, QA and triage beads under it; attach the phase-end graph once, at plan time:

```
sc-compose bead pour .claude/skills/atm-bd-lite/formulas/sprint-group.formula.toml.j2 --request <sprint-request.json> --json
sc-compose bead attach .claude/skills/atm-bd-lite/formulas/phase-end.formula.toml.j2 --request <phase-end-request.json> --json
```

All work lands on a single /sc-gh-stack. Cron assigns every ready bead to the agent named in it.
