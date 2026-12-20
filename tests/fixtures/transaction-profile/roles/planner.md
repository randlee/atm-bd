# planner
Pour each wave and its wave-end graph; pour the phase-end graph once, at plan time:
```
sc-compose bead pour formulas/wave.formula.toml.j2 --request <wave-request.json> --json
sc-compose bead pour formulas/wave-end.formula.toml.j2 --request <wave-end-request.json> --json
sc-compose bead pour formulas/phase-end.formula.toml.j2 --request <phase-end-request.json> --json
```
