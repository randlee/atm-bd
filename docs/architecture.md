# atm-bd architecture

atm-bd is a profile development kit: a profile-neutral engine plus profiles
that plug into it. Records live under `docs/atm-bd/`: requirements and NFRs in
`requirements/` (REQ-ABD-*, NFR-ABD-*), decisions in `adr/` (ADR-ABD-*), and
designs in `design/`.

## Layers

| Layer | Where | What it owns |
|---|---|---|
| Types and wire | `crates/atm-bd-types/src` (`wire.rs`, `hook.rs`, `plugin.rs`, `phase_config.rs`, `framework.rs`) | Hook protocol, phase config and plugin contracts, exposed to Python as `atm_bd_types` |
| Install | `atm_bd/cli.py` `install`, `plugins.py`, `venvs.py`, `marketplace.py` | Copies a profile's files into a repository, pins its version environment, fetches marketplace assets |
| Lint | `atm_bd/lint.py` | Checks installed profile files and references against their install record |
| Compile | `atm_bd/cli.py` `compile_profile`, `atm_bd/compiler/transaction_compiler.py` | Renders a profile's templates against the repository and reports issues (`compile-ci.md`) |
| Verify | `atm_bd/cli.py` `verify`, `atm_bd/plan/plan_checks.py`, `plan_graph.py`, `phase.py` | Validates a phase file and its bead plan before start |
| Cron | `atm_bd/cli.py` `cron`/`queues`, `cron_collect.py`, `nag.py` | Dispatches ready beads to members within capacity and sends reminders; one bad bead never stops a tick |
| Hooks | `atm_bd/route_hook.py`, `atm_bd/routes.py`, the profile's `[[routes]]` table, profile `scripts/` | Task assign, start and close hooks between ATM tasks and beads |
| Reports | `atm_bd/phase_report.py`, `atm_bd/reports/release_reports.py`, `site_build.py` | Phase, compiler and install reports, published under `site/reports/` |

`atm_bd/cli.py` `start`/`stop` register and disable a phase's hooks and cron.
`instructions.py` resolves an identity's startup lines. Beads access goes through `bd.py`; ATM through `atm.py`.

Flat modules under `python/atm_bd/` are the stable public import surface. The `compiler/`, `plan/` and `reports/` directories are internal implementation groupings, so their members can move without changing the public API.

Stable importable modules are `atm_bd.atm`, `atm_bd.bd`, `atm_bd.cli`,
`atm_bd.cron_collect`, `atm_bd.cron_errors`, `atm_bd.hook_protocol`,
`atm_bd.models`, `atm_bd.nag`, `atm_bd.phase`, `atm_bd.phase_report`,
`atm_bd.phase_report_layout`, `atm_bd.plan_graph`, `atm_bd.plugins`,
`atm_bd.profile`, `atm_bd.relations`, `atm_bd.route_hook`, `atm_bd.routes`,
`atm_bd.site_build`, `atm_bd.venvs`, `atm_bd.qa`, `atm_bd.orchestration`,
and `atm_bd_types`. These include the modules consumed by hexide-bd and the
names pinned in `docs/plans/phase-g/design.md`. The `atm_bd.__main__` command
entry point also retains its path; importing it runs the CLI.

## Profiles

Each profile lives in `plugins/<profile>/` (`profile.toml`, `SKILL.md`,
`templates/`, `formulas/`, `scripts/`, `roles/`, `tests/`). The shipped profile
is `python/atm_bd_lite`. The engine never names a profile; a profile extends it
through the plugin contract and its own templates.
