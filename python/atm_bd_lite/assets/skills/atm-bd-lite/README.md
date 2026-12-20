# atm-bd-lite

atm-bd-lite is the reference profile bundled with the
[atm-bd framework](https://github.com/randlee/atm-bd/blob/develop/README.md). It defines a lightweight dev/QA process
with roles, formulas, task hooks and a cron dispatcher. The
[profile skill](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/SKILL.md) and
[workflow graph](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/GRAPH.md) describe its process.

## Quick start

From the repository where the phase will run, with Python 3.11+, ATM, Beads
and sc-compose installed:

```sh
pip install atm-bd
atm-bd install atm-bd-lite
atm-bd compile atm-bd-lite
```

Resolve any compiler issues before proceeding. A successful compile has zero
issues and writes `site/reports/v<atm-bd-version>/atm-bd-lite/compiler.html` and `compiler.json`.
The [CI guide](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/compile-ci.md) explains how to run the check in a
profile repository.

Create `.atm-bd/phase-<phase>.toml` for your team and phase, using the
[phase template](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/phase-template.toml) as a starting point. Set
`team`, `phase-lead`, `lead`, `root`, `plan`, `integration_branch`, and `[plugin] profile` to
`"atm-bd-lite"`; provide the profile settings needed by your workflow. Configure
the lite policy and team identities as described in the
[profile skill](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/SKILL.md). Use `/atm-beads` to write the plan directly in Beads. Attach the profile graph as described in the skill. Export the plan index and DAG, commit them with the phase file to the integration branch, then verify and start the phase:

```sh
atm-bd plan-export --phase <phase>
# Commit the exported index, DAG and phase file to the integration branch.
atm-bd verify --phase <phase>
atm-bd start --phase <phase>
```

Use a real phase name in place of `<phase>`. Stop its registrations when the
phase is over:

```sh
atm-bd stop --phase <phase>
```

## Cron loop

Each lite tick calls the shared `close_parents` helper, reads the phase's
beads once with `bd list` and derives ready from that list, calls `assign_actions`, and returns the resulting ATM actions
and any skips. Eligible unassigned parents close after their children and
blockers are closed; assignments use the named agent, template, roster and
capacity. A bad individual bead is reported without stopping other work. A
failed shared command or deadline is reported as a refused tick. The
[implementation](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/scripts/atm-bd-cron-impl.py) and
[shared helpers](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd/cron_collect.py) are
the source for the current behavior.

## Roles and lifecycle

Lite declares [lead, dev and QA roles](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/roles.toml).
The lead plans and coordinates the work; dev implements it; QA checks it.
The [sprint and finding formulas](https://github.com/randlee/atm-bd/tree/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/formulas) define
work and dependencies, and the phase-end formula describes landing and review.
The profile's task hooks and templates govern task start and close. See the
[workflow graph](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/GRAPH.md) for the full sequence.

`atm-bd start` registers the profile's hooks and cron for the phase;
`atm-bd stop` ends them. The compiler report is a static profile check, so a
live phase still needs its configured team, work records and external tools.
