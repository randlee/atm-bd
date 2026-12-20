# Phase i (hotfix): plan files land where the phase file says

Request (Rand 2026-12-20, relayed by ab-lead): "plan-export ignores the phase file's plan= path and writes plans/ at the repo root (phases f, g, h all hit it)." The sprint was to (1) make export write exactly the phase file's plan path, (2) move plans/phase-f and plans/phase-g into docs/plans/, and (3) add a test.

Base: develop beee2f6c (0.26.0).

## Measured on the base
- (1) Export already writes the configured path. cli.py:42 plan_export passes the phase file's `plan` to plan_graph.export_graph, which writes `repo / plan`. The existing test test_plan_checks.py:573 test_graph_export_uses_configured_plan_location covers it.
- (2) Already on develop, from phase g's g-end-r1 (#580): there is no root plans/, and every .atm-bd/phase-*.toml has plan = docs/plans/....
- Cause: phases f, g and h set `plan = "plans/..."` because the planner followed stale guidance. Tracked legacy copies under .claude/, .codex/ and .cursor/skills/atm-beads/resources/planning.md:52 still say "Set the phase file's plan to plans/phase-<x>/phase-<x>.jsonl". The installer puts resources under .atm-bd/<skill>/resources/ (plugins.py:439), where the current text reads "Read the phase file's repository-relative plan path". The legacy harness copies are no longer installed but are still tracked. atm-bd-lite/resources/pour.md is in the same state.

## Scope
Delete the 15 stale tracked legacy resource copies: .{claude,codex,cursor}/skills/atm-beads/resources/{planning,atm-beads-plan-guidelines,importing-md-plan,troubleshooting}.md and .{claude,codex,cursor}/skills/atm-bd-lite/resources/pour.md. Only after checking that nothing reads those paths. No code, hook or cron change.
