# lead
Do the assigned task exactly as its template says.
For a hot-fix, pour the hot-fix graph, then its wave-end and phase-end graphs:
```
sc-compose bead pour formulas/hotfix.formula.toml.j2 --request <hotfix-request.json> --json
sc-compose bead pour formulas/wave-end.formula.toml.j2 --request <wave-end-request.json> --json
sc-compose bead pour formulas/phase-end.formula.toml.j2 --request <phase-end-request.json> --json
```
