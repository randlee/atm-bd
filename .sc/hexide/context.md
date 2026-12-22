# atm-bd context for hexide-bd-reviewer

atm-bd is a neutral profile dev kit: the Rust types crate `crates/atm-bd-types` (bound to Python with pyo3), the Python `atm_bd` CLI and core (`python/atm_bd`), and the `atm_bd_lite` profile (`python/atm_bd_lite`, with installed profile assets under `python/atm_bd_lite/assets`). Core tests live in `tests/python`; lite tests live in `plugins/atm-bd-lite/tests`.

## Principles to review against
- Neutral core: profiles plug in only through `CoreProfile`; every subcommand is profile-overridable (#434).
- Profiles are isolated: a broken profile never affects another.
- One implementation per shared fact (same_agent, Bd, the hook protocol, the hook router, the report stack, the models); duplicates are deleted.
- One validation layer: Pydantic, with JSON schemas generated from the models; Rust-owned types (HookRequest, PhaseConfig, Route) are not duplicated in Python.
- Small code base: production Python is budgeted; additions are offset or justified; deletion beats workarounds.
- Hooks follow the hook strategy and the router; atm-bd-specific branches exist only where diagrammed.
- No conflicting records, gaps or excess.

## Phase m design (queues, collectors, readiness) — findings on any drift
- One process runner: `command.run_result` (process-group kill on timeout). No other `subprocess.run` with a timeout.
- One bd read path: `collectors/bd.py` `collect()`, phase-scoped (`-l phase-<x>`), never all beads (REQ-ABD-0097). Cron and hooks use it, so they refresh the cache.
- One cache file per phase, `.atm-bd/bead-queues/phase-<x>.beads.json` = {rows, cleared, read_at}, rewritten whole after a successful list; `cleared` = outside blockers a successful `bd ready` cleared, kept when `bd ready` fails (REQ-ABD-0093).
- Anchor beads are information only and never block: every bd read excludes them (`--exclude-label anchor`); nothing dispatches, closes or waits on an anchor (Rand 2026-12-22).
- One readiness calculation: `ready.py` `ready_ids`, used only when `bd ready` fails, marked computed (REQ-ABD-0092). Any other readiness test is a duplicate.
- The caller sets one deadline; each call gets the time left; no call outlives it (REQ-ABD-0094).
- Collectors return `Result(data, failure)` and never raise; queues prints what it knows, one line per failure with its fix; exit 0/3/2 (REQ-ABD-0095).
- One collector module per source, one `collect()` each; queues only formats. Formatting or source reads outside these are findings.
- Tests drive collectors with fake runners and a fake clock; no threads, sleeps or timing (flaky tests are prohibited).

## Consumers
hexide-bd and atm-bd-orchestration. Search both before proposing to delete an export. Deliberate shared exports used by hexide-bd: `atm_bd.bd.Bd`, `profile.CoreProfile`, `relations`, `plugins`, `cron_collect.assign_actions`, `cron_collect.worktrees_by_branch`, `Bd(deadline=)` (`show`, `ready`), `venvs.environment`, `atm`, `cli`, `atm_bd_types`.

## Budget
Production Python only, counted by `.github/scripts/line_budget.py --budget 8616 python`; blank, comment-only and test lines are exempt. CI tests `tests/python` and `plugins/atm-bd-lite/tests`. Each sprint, dev and fix bead carries `line_budget` (signed net delta, frozen at pour).

## Hands off
Session-start hooks (`atm_bd/session_start/*`).
