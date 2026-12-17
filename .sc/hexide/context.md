# atm-bd context for hexide-bd-reviewer

atm-bd is a neutral profile dev kit: the Rust types crate `crates/atm-bd-types` (bound to Python with pyo3), the Python `atm_bd` CLI and core, and the `atm_bd_lite` profile (`plugins/atm-bd-lite`).

## Principles to review against
- Neutral core: profiles plug in only through `CoreProfile`; every subcommand is profile-overridable (#434).
- Profiles are isolated: a broken profile never affects another.
- One implementation per shared fact (same_agent, Bd, the hook protocol, the hook router, the report stack, the models); duplicates are deleted.
- One validation layer: Pydantic, with JSON schemas generated from the models; Rust-owned types (HookRequest, PhaseConfig, Route) are not duplicated in Python.
- Small code base: production Python is budgeted; additions are offset or justified; deletion beats workarounds.
- Hooks follow the hook strategy and the router; atm-bd-specific branches exist only where diagrammed.
- No conflicting records, gaps or excess.

## Consumers
hexide-bd and atm-bd-orchestration. Search both before proposing to delete an export. Deliberate shared exports used by hexide-bd: `atm_bd.bd.Bd`, `profile.CoreProfile`, `relations`, `plugins`, `cron_collect.assign_actions`, `venvs.environment`, `atm`, `cli`, `atm_bd_types`.

## Budget
Production Python only, counted by `.github/scripts/line_budget.py` over `crates/atm-bd-types/python` and `plugins/atm-bd-lite/scripts`; blank, comment-only and test lines are exempt. Each sprint, dev and fix bead carries `line_budget` (signed net delta, frozen at pour).

## Hands off
Session-start hooks (`atm_bd/session_start/*`).
