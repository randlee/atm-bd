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
| Compile | `atm_bd/cli.py` `compile_profile`, `transaction_compiler.py` | Renders a profile's templates against the repository and reports issues (`compile-ci.md`) |
| Verify | `atm_bd/cli.py` `verify`, `plan_checks.py`, `plan_graph.py`, `phase.py` | Validates a phase file and its bead plan before start |
| Cron | `atm_bd/cli.py` `cron`/`queues`, `cron_collect.py`, `nag.py` | Dispatches ready beads to members within capacity and sends reminders; one bad bead never stops a tick |
| Hooks | `atm_bd/route_hook.py`, `atm_bd/routes.py`, the profile's `[[routes]]` table, profile `scripts/` | Task assign, start and close hooks between ATM tasks and beads |
| Reports | `atm_bd/phase_report.py`, `release_reports.py`, `site_build.py` | Phase, compiler and install reports, published under `site/reports/` |

`atm_bd/cli.py` `start`/`stop` register and disable a phase's hooks and cron.
`instructions.py` resolves an identity's startup lines. Beads access goes through `bd.py`; ATM through `atm.py`.

## Profiles

Each profile lives in `plugins/<profile>/` (`profile.toml`, `SKILL.md`,
`templates/`, `formulas/`, `scripts/`, `roles/`, `tests/`). The shipped profile
is `plugins/atm-bd-lite`. The engine never names a profile; a profile extends it
through the plugin contract and its own templates.
