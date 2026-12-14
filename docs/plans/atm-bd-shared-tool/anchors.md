# Anchors - atm-bd-shared-tool

Constraints captured during planning. Each anchor is a testable statement written by the orchestrator and approved by the user; the user's verbatim words are kept beneath it as provenance. Every anchor is judged at the planning gate and again at the development gate. Edit `anchors.json`, not this file; this file is rendered.

Intent: `docs/plans/atm-bd-shared-tool/intent.md`

| ID | Status | Summary | Stated |
| --- | --- | --- | --- |
| ANC-001 | locked | A2 | 2026-11-30 |
| ANC-002 | locked | A3 | 2026-11-30 |
| ANC-003 | locked | A7 | 2026-11-30 |
| ANC-004 | locked | A10a | 2026-11-30 |
| ANC-005 | locked | A1b | 2026-11-30 |
| ANC-006 | locked | A10b | 2026-11-30 |
| ANC-007 | locked | A0 | 2026-11-30 |
| ANC-008 | locked | A1a | 2026-11-30 |
| ANC-009 | locked | A4a | 2026-11-30 |
| ANC-010 | locked | A4b | 2026-11-30 |
| ANC-011 | locked | A5 | 2026-11-30 |
| ANC-012 | locked | A6 | 2026-11-30 |
| ANC-013 | locked | A8 | 2026-11-30 |
| ANC-014 | locked | A9 | 2026-11-30 |
| ANC-015 | locked | A11a | 2026-11-30 |
| ANC-016 | locked | A11b | 2026-11-30 |
| ANC-019 | locked | role: atm-bd instructions must select the role text it returns usi | 2026-12-12 |
| ANC-021 | locked | role: Every role line that atm-bd instructions returns must name t | 2026-12-12 |
| ANC-025 | locked | role: Every formula file and role file installed or read by atm-bd | 2026-12-12 |
| ANC-054 | locked | templates: shared files in base folder | 2026-12-12 |
| ANC-055 | retired | templates: lint conflict on duplicate | 2026-12-12 |
| ANC-056 | locked | templates: template folder per profile | 2026-12-12 |
| ANC-057 | locked | templates: checksum per installed file | 2026-12-12 |
| ANC-058 | locked | templates: base installed with profile | 2026-12-12 |
| ANC-059 | locked | templates: one copy of base files | 2026-12-12 |
| ANC-061 | locked | role: When a repository provides a role file for a role, atm-bd in | 2026-12-12 |
| ANC-062 | locked | role: When several in-progress phases select the same role file, a | 2026-12-12 |
| ANC-063 | locked | role: atm-bd instructions must print the same role text for the cl | 2026-12-12 |
| ANC-064 | locked | role: repo text for all profiles | 2026-12-12 |
| ANC-065 | locked | templates: formula folder per profile | 2026-12-12 |
| ANC-066 | locked | role: When a repository provides role text for one profile, atm-bd | 2026-12-12 |
| ANC-075 | locked | skills: SKILL.md per harness | 2026-12-12 |
| ANC-076 | locked | agents: agent file per harness | 2026-12-12 |
| ANC-078 | locked | scripts: env per call from settings | 2026-12-12 |
| ANC-079 | locked | references: one set in profile or base | 2026-12-12 |
| ANC-085 | locked | settings: [provider] per repo | 2026-12-12 |
| ANC-091 | locked | settings: no hand-edit merge overrides | 2026-12-12 |
| ANC-092 | locked | settings: report overrides at upgrade | 2026-12-12 |
| ANC-093 | locked | implementation: repo setting selects class | 2026-12-12 |
| ANC-094 | locked | implementation: repo module importable | 2026-12-12 |
| ANC-095 | locked | implementation: reported at upgrade | 2026-12-12 |
| ANC-105 | locked | install: lists .local overrides | 2026-12-12 |
| ANC-106 | locked | install: warn before overwrite | 2026-12-12 |
| ANC-107 | locked | install: force overwrites | 2026-12-12 |
| ANC-116 | locked | base: declared in profile.toml | 2026-12-12 |
| ANC-117 | locked | base: written on install and upgrade | 2026-12-12 |
| ANC-118 | locked | base: profiles upgraded together | 2026-12-12 |
| ANC-119 | locked | base: install one or both | 2026-12-12 |
| ANC-120 | locked | base: kept while named | 2026-12-12 |
| ANC-121 | locked | templates: one set per repo | 2026-12-12 |
| ANC-122 | locked | templates: callable from skills/agents | 2026-12-12 |
| ANC-123 | locked | templates: callable by atm task assign | 2026-12-12 |
| ANC-124 | locked | templates: committed | 2026-12-12 |
| ANC-125 | locked | install: never touches .local | 2026-12-12 |
| ANC-126 | locked | install: no overwrite without force | 2026-12-12 |
| ANC-127 | locked | quality-policy: install never writes | 2026-12-12 |
| ANC-128 | locked | quality-policy: missing file warns | 2026-12-12 |
| ANC-129 | locked | settings: phase files committed | 2026-12-12 |
| ANC-130 | locked | settings: installed.toml committed | 2026-12-12 |
| ANC-131 | locked | settings: profile definition defaults | 2026-12-12 |
| ANC-132 | locked | settings: team settings stay with ATM | 2026-12-12 |
| ANC-133 | locked | settings: agent env stays env | 2026-12-12 |
| ANC-134 | locked | settings: cron schedule is a setting | 2026-12-12 |
| ANC-135 | retired | settings: interpreter per machine | 2026-12-12 |
| ANC-137 | locked | templates: install registers wheel drop-in | 2026-12-12 |
| ANC-138 | locked | templates: repo template overrides wheel | 2026-12-12 |
| ANC-139 | locked | templates: sc-compose files may move to wheel | 2026-12-12 |
| ANC-140 | locked | templates: keep repo copies until tested | 2026-12-12 |
| ANC-141 | locked | settings: timeouts are settings | 2026-12-12 |
| ANC-143 | locked | bd: never query all beads | 2026-12-12 |
| ANC-144 | locked | bd: phase filter excludes anchors | 2026-12-12 |
| ANC-145 | locked | bd: single bd list call | 2026-12-12 |
| ANC-146 | locked | roles: one copy, profile or base folder | 2026-12-12 |
| ANC-147 | locked | bd: no fail-fast timeouts | 2026-12-12 |
| ANC-148 | locked | prerelease: lets hexide-bd build ahead | 2026-12-12 |
| ANC-149 | locked | Cancelled phase reports document work and issues | 2026-12-13 |

## ANC-001

Anchor: Each cron function and each ATM hook function of a profile must return its actions as a list of ATM commands.

> atm hook/cron functions return atm command[] with atm commands.

Said by Rand, rev3 candidate A2, 2026-11-30. Status: locked. Version 1.

Summary: A2

Scope: the atm-bd repository, profile cron and hook functions

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A7, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-6`: Governed by plan item A7, outside phase r2's sprint scope; this sprint deletes unused Rust types only.

Fixtures:
- pass: The updated profile ATM hook now returns its actions as an ATM command list. `tests/test_profile.py::test_hook_returns_command_list` passes and checks both the returned list and the ATM command type of each element.
- fail: Changed the profile ATM hook to return a mapping keyed by action ID. In `profile.py`, callers now consume `return {action.id: action}` instead of a list.

## ANC-002

Anchor: The atm-bd tool must not write phase state or task state to a file.

> Tracking state in files is a recipient for overcomplication.

Said by Rand, rev3 candidate A3, 2026-11-30. Status: locked. Version 1.

Summary: A3

Scope: the atm-bd repository, the atm-bd tool

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-6`: No phase r2 plan item touches this; this sprint deletes unused Rust types only.
- `abd-r2-5`: No phase r2 plan item touches this; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it writes no phase or task state.

## ANC-003

Anchor: A phase hook must check that the phase it is called for runs a profile the hook was created for.

> the phase hook must identify that the current phase is running the profile(s) it is created for.

Said by Rand, rev3 candidate A7, 2026-11-30. Status: locked. Version 1.

Summary: A7

Scope: the atm-bd repository, every profile's ATM hooks

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A7, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-6`: Governed by plan item A7, outside phase r2's sprint scope; this sprint deletes unused Rust types only.

Fixtures:
- pass: The lite start hook reads the selected profile for the phase named in the call and checks it against lite. test_start_hook_uses_called_phase_profile sets the called phase's profile to swarm while the other phase runs lite, then verifies the hook returns no start actions for the called phase. The same test verifies that changing the called phase's profile to lite permits the start actions.
- fail: The lite-only phase close hook now deliberately skips the called phase's profile check. It runs for any phase, including phases configured for swarm.

## ANC-004

Anchor: Plan validation must run through the subcommand `atm-bd verify --phase <x>`.

> I think validation needs to move to a 'atm-bd verify --phase <x>' subcommand.  This would allow a 'plug-in' to call custom validation code.

Said by Rand, rev3 candidate A10a, 2026-11-30. Status: locked. Version 1.

Summary: A10a

Scope: the atm-bd repository, plan validation

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A5, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-1`: Governed by plan item A5, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-6`: Governed by plan item A5, outside phase r2's sprint scope; this sprint deletes unused Rust types only.
- `abd-r2-3`: Governed by plan item A5, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it does not change atm-bd verify --phase.

Fixtures:
- pass: In test_verify_rejects_invalid_plan, a fixture loads an invalid plan for phase alpha, invokes atm-bd verify --phase alpha, and asserts a nonzero exit with the plan validation error. The assertion passed.
- fail: atm-bd start now runs all plan validation. atm-bd verify --phase alpha only prints the phase name and never validates its plan.

## ANC-005

Anchor: The close hook of an atm-bd profile must contain at most 150 lines.

> start w/ 100 for cron, 100 for close hook.

Said by Rand, rev3 A1b; Rand 18:22 "yes", via arch-ai; amended by Rand, 1 Dec 16:22 PT, 2026-12-01: "150 is fine" (close hook limit 100 -> 150; cron limit unchanged), 2026-11-30. Status: locked. Version 2.

Summary: A1b

Scope: the atm-bd repository, the task-close hook of atm-bd-lite

Deterministic check to pair with the development gate: Count lines in the atm-bd-lite task-close hook source file once its migration path is established; the count must be <= 150. Path: TBD by migration.

Fixtures:
- pass: The atm-bd-lite task-close hook is exactly 150 lines. The command wc -l scripts/lite-close.py printed 150 scripts/lite-close.py.
- fail: The delivered atm-bd-lite task-close hook now contains 151 lines. The change intentionally leaves the hook one line over the 150-line cap.

## ANC-006

Anchor: The subcommand `atm-bd verify --phase <x>` must allow a profile plug-in to run its own validation code.

> I think validation needs to move to a 'atm-bd verify --phase <x>' subcommand.  This would allow a 'plug-in' to call custom validation code.

Said by Rand, rev3 A10b; Rand 18:22 "yes", via arch-ai, 2026-11-30. Status: locked. Version 1.

Summary: A10b

Scope: the atm-bd repository, the `verify` subcommand of the atm-bd tool and the validation code of the profiles atm-bd-lite, hexide-lite and hexide-swarm

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A5, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-6`: Governed by plan item A5, outside phase r2's sprint scope; this sprint deletes unused Rust types only.

Fixtures:
- pass: Running atm-bd verify --phase alpha can now invoke the custom validation code supplied by alpha’s selected profile plug-in. The integration test test_verify_uses_profile_validator confirms the command calls that plug-in’s validator.
- fail: The new verify --phase implementation runs only built-in validation and never calls any profile plug-in validator, even when the selected profile provides one.

## ANC-007

Anchor: Code must not be moved into the atm-bd repository before the REQ and ADR records for that code are in place in the atm-bd repository.

> I don't want it 'moved' w/out getting records in place first.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A0

Scope: the atm-bd repository, every pull request that adds code under the atm-bd tool or the atm-bd-lite profile

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A0, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-6`: Governed by plan item A0, outside phase r2's sprint scope; this sprint deletes unused Rust types only.
- `abd-r2-3`: Governed by plan item A0, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-4`: A fix citing an existing record, adding none: REQ-ABD-0063 line 26 already requires the plan bead read to use the shared bd module (ANC-143/144/145), which this sprint's Bd method implements.

## ANC-008

Anchor: The cron of an atm-bd profile must not exceed 100 lines.

> start w/ 100 for cron, 100 for close hook.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A1a

Scope: the atm-bd repository, the cron script of atm-bd-lite

Deterministic check to pair with the development gate: Count lines in the atm-bd-lite cron script; the count must be <= 100. Path: TBD by migration.

Fixtures:
- pass: The shipped atm-bd-lite cron script is within the 100-line cap. The size check ran wc -l scripts/lite-cron.py and recorded 96 scripts/lite-cron.py.
- fail: The delivered atm-bd-lite cron script is 106 lines. The change intentionally ships it above the 100-line cap.

## ANC-009

Anchor: Supporting a profile in the atm-bd tool must not add configuration files to manage.

> Avoid the temptation to write a bunch of additional config files/python to manage.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A4a

Scope: the atm-bd repository, the atm-bd tool when it supports the profiles atm-bd-lite, hexide-lite and hexide-swarm

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A4, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_hexide_swarm_keeps_existing_config recorded all configuration paths in a scratch repository and in its user configuration directory, then installed and selected hexide-swarm through atm-bd. The assertion that the configuration path inventory was identical before and after passed.
- fail: To use hexide-lite, atm-bd now requires the repository team to create and update a new hexide-lite-settings.toml alongside all of its existing configuration files.

## ANC-010

Anchor: The atm-bd tool must auto-discover the dependency graph (DAG) of a phase.

> The software should auto-discover as much as possible (including DAG).

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A4b

Scope: the atm-bd repository, the atm-bd tool's `queues` and `cron` subcommands

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-5`: No phase r2 plan item touches this; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it does not change DAG discovery.

## ANC-011

Anchor: The atm-bd `queues`, `cron` and `console` subcommands must all work for a phase that runs a hexide profile.

> Note:  atm-bd queries sub command shows state of project today (and for hexide).  queries, cron and console sub command all need to be supported in hexide.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A5

Scope: the atm-bd repository, the `queues`, `cron` and `console` subcommands of the atm-bd tool, run on a hexide-lite or hexide-swarm phase

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item F1, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-2`: Governed by plan item F1, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-6`: Governed by plan item F1, outside phase r2's sprint scope; this sprint deletes unused Rust types only.
- `abd-r2-5`: Governed by plan item F1, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it does not change queues, cron or console behavior for any profile.

## ANC-012

Anchor: Code from atm-bd-orchestration's queues, cron and console must not be copied into atm-bd without a prior architecture review of that code.

> Do not copy the mess from atm-bd without an architecture review first

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A6

Scope: the atm-bd repository, the `queues`, `cron` and `console` code of the atm-bd tool

## ANC-013

Anchor: A phase file must select its orchestration with a line of the form `profile = "<name>"`, for example `profile = "hexide-lite"` or `profile = "hexide-swarm"`.

> `profile = "hexide-lite"` or `profile = "hexide-swarm"` <-- yes

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A8

Scope: the atm-bd repository, the phase files `.atm-bd/phase-<x>.toml` read by the atm-bd tool

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: No phase r2 plan item touches this; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: No phase r2 plan item touches this; this sprint changes the A2 install layout only.
- `abd-r2-3`: No phase r2 plan item touches this; this sprint adds profile-bases (A6) only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it does not change how the profile line is read.

## ANC-014

Anchor: The pydantic models used for validation must first be ported to atm-bd as they are, with the same version as atm-bd.

> I think the next this we will want to port to atm-bd is the pydantic models that are used for validation.  We should port these are they are first w/ the same version as atm-bd.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A9

Scope: the atm-bd repository, the pydantic bead validation models in `bead_schema.py`

## ANC-015

Anchor: Every ADR and REQ in the atm-bd repository must be created with the record template of the randlee/raptor repository.

> Remember all adr/req created with raptor template and pass judge-jev quality from the start.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A11a

Scope: the atm-bd repository, every ADR and REQ record file under `docs/`

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: This code sprint writes no ADR or REQ; A2's records are sprint r2-1's (raptor template there).
- `abd-r2-3`: This code sprint writes no ADR or REQ; A6's records are sprint r2-1's (raptor template there).

## ANC-016

Anchor: Every ADR and REQ in the atm-bd repository must pass the `quality` check of the judge-jev skill before the pull request that adds it is merged.

> Remember all adr/req created with raptor template and pass judge-jev quality from the start.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A11b

Scope: the atm-bd repository, every ADR and REQ record file under `docs/`

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A0, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-2`: This code sprint writes no ADR or REQ; A2's records are sprint r2-1's, which must pass judge-jev before this merges.

## ANC-019

Anchor: atm-bd instructions must select the role text it returns using the ATM_TEAM and ATM_IDENTITY environment variables and the phases currently in progress.

> The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress.

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement), 2026-12-12. Status: locked. Version 1.

Summary: role: atm-bd instructions must select the role text it returns usi

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A3, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_instructions_selects_caller_and_active_profiles invokes atm-bd instructions with fixed fixtures. Switching ATM_TEAM while holding ATM_IDENTITY and phase states fixed changes the team-specific role text. Switching ATM_IDENTITY with the team and phases fixed changes the caller role text. Switching only the in-progress phase from lite to swarm changes the selected profile role text. The test asserts each output change.
- fail: atm-bd instructions now always returns the configured default team’s lite profile role text. The command ignores ATM_TEAM, ATM_IDENTITY and the phases currently in progress.

## ANC-021

Anchor: Every role line that atm-bd instructions returns must name the profile the role belongs to.

> a) one or more roles may be in use at the same time.  (these should be deduplicated).  instructions should include what profile they are associated with.

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement), 2026-12-12. Status: locked. Version 1.

Summary: role: Every role line that atm-bd instructions returns must name t

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-5`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-1`: atm-bd instructions role lines are plan item A3; this sprint writes the A2 and A6 records only.

Fixtures:
- pass: test_instructions_prefixes_each_profile_role_line runs atm-bd instructions against fixture roles for active lite and swarm phases. Each role file has two distinct lines. The test asserts the complete output contains lite’s name on each of its two lines and swarm’s name on each of its two lines.
- fail: atm-bd instructions now puts the profile name on a section heading only. All the actual role lines under the heading are emitted without the profile name.

## ANC-025

Anchor: Every formula file and role file installed or read by atm-bd must sit under a directory path that contains the name of the profile, or of the profile-base (ANC-146), that owns it.

> we do not want any formulas, roles, outside of a directory structure that includes <profile> in path.

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement), 2026-12-12. Status: locked. Version 2.

Summary: role: Every formula file and role file installed or read by atm-bd

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

## ANC-054

Anchor: When a profile declares a profile-base, atm-bd install must write the formula and template files that the profile-base provides to .atm-bd/<profile-base>/ and not to .atm-bd/<profile>/.

> shared templates (shared between hexide-bd-lite and -swarm? / 13:15 'yes, anchor these decisions.' (accepting arch-ai's proposal) / 12:11 'we should consider supporting profile-bases ... hexide-bd is a profile-base (not a end-user profile)'

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates), 2026-12-12. Status: retired. Version 2. Superseded by Rand 2026-12-14 07:47 PT (relayed by arch-ai, message 01M9TKTQ6VXHHN287SW2NW2VJP): 'This won't work: and that no two profiles own the same file. I tell you this every time you list it. There are shared files.' A path written by several profiles is a shared file; lint checks only that its copies are byte-identical (REQ-ABD-0080 v0.3.0).

Summary: templates: shared files in base folder

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6, outside phase r2's sprint scope; this sprint changes the A2 install layout only.

Fixtures:
- pass: atm-bd install puts both base-provided formulas and base-provided templates only in the declared base's directory. For a hexide-bd-lite installation, test_install_base_layout checks .atm-bd/hexide-bd/formulas/shared.toml and .atm-bd/hexide-bd/templates/shared.j2 are present and checks neither file exists under .atm-bd/hexide-bd-lite/.
- fail: When hexide-bd-lite declares hexide-bd as its base, atm-bd install writes the base formulas and templates to both .atm-bd/hexide-bd/ and .atm-bd/hexide-bd-lite/. This delivers a copy of every base file in the consuming profile directory.

## ANC-055

Anchor: atm-bd lint must report a conflict when two profiles, or a profile and its profile-base, both provide a file at the same installed path.

> 10:45 'if plugins/hexide-bd-lite and plugins/hexide-bd-swarm both defined the same file, this would be a conflict that atm-bd lint must pick-up. if plugins/hexide-bd-lite and plugins/hexide-bd defined the same file, this would be a conflict that atm-bd lint must pick up.' / 13:15 'yes, anchor these decisions.' (accepting arch-ai's proposal)

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates), 2026-12-12. Status: locked. Version 1.

Summary: templates: lint conflict on duplicate

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-5`: Governed by plan item A6, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_lint_reports_duplicate_installed_paths sets up two fixtures. In one, lite and swarm each provide a file mapped to the same installed template path. In the other, lite and its declared base each provide a file mapped to the same installed formula path. The test invokes atm-bd lint for each fixture and asserts that the command reports a conflict for that shared installed path.
- fail: When two profiles provide a file at the same installed path, atm-bd lint chooses the first profile and reports no conflict. It also reports no conflict when a profile and its base both provide a file at the same installed path.

## ANC-056

Anchor: atm-bd install must write each template file that only one profile provides to .atm-bd/<profile>/templates/ in the repository.

> ok, so if they land in a single folder, how is that folder resolved? / 13:15 'yes, anchor these decisions.' (accepting arch-ai's proposal)

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates), 2026-12-12. Status: locked. Version 1.

Summary: templates: template folder per profile

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_install_template_from_one_profile passed. It invoked atm-bd install in a fixture repository where hexide-bd-lite alone supplied review.j2 and asserted that the installed file existed at .atm-bd/hexide-bd-lite/templates/review.j2 with the supplied content.
- fail: atm-bd install writes lite-review.j2, which only hexide-bd-lite provides, to the repository path .atm-bd/templates/lite-review.j2. It writes no copy to .atm-bd/hexide-bd-lite/templates/.

## ANC-057

Anchor: atm-bd install must record a checksum for each formula file and template file it writes under .atm-bd/.

> ok, so if they land in a single folder, how is that folder resolved? / 13:15 'yes, anchor these decisions.' (accepting arch-ai's proposal)

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates), 2026-12-12. Status: locked. Version 1.

Summary: templates: checksum per installed file

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: atm-bd install now records a checksum for every formula and template file it writes under .atm-bd/. The integration test test_asset_checksum_inventory enumerates all such written files and asserts that the installer records each file's own computed checksum under its installed path.
- fail: The shipped atm-bd install writes formulas and templates under .atm-bd/. It saves only one checksum for the profile bundle and explicitly saves no checksum associated with each installed formula or template file.

## ANC-058

Anchor: When atm-bd install installs a profile that declares a profile-base, it must also install that profile-base's formula and template files.

> shared templates (shared between hexide-bd-lite and -swarm? / 13:15 'yes, anchor these decisions.' (accepting arch-ai's proposal)

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates), 2026-12-12. Status: locked. Version 1.

Summary: templates: base installed with profile

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6, outside phase r2's sprint scope; this sprint changes the A2 install layout only.

Fixtures:
- pass: test_install_declared_base_materializes_assets starts with an empty fixture repository and a profile whose profile.toml declares hexide-bd as its base. The fixture base contains one formula and one template. The test runs atm-bd install for that profile and asserts both files now exist with the fixture contents under the installed base folder.
- fail: When atm-bd install installs a profile declaring a base with formula and template files, it writes that base’s formula files but deliberately skips its template files. Installing the profile never writes its base’s templates.

## ANC-059

Anchor: After atm-bd install has installed two profiles that declare the same profile-base, the repository must contain exactly one copy of each formula and template file that the profile-base provides.

> shared templates (shared between hexide-bd-lite and -swarm? / 13:15 'yes, anchor these decisions.' (accepting arch-ai's proposal)

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates), 2026-12-12. Status: locked. Version 1.

Summary: templates: one copy of base files

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6, outside phase r2's sprint scope; this sprint changes the A2 install layout only.

Fixtures:
- pass: test_install_two_profiles_one_base passed. It installed two profiles declaring base demo through atm-bd install, then recursively counted copies of every base-provided formula and template in the repository. The fixture base provided common.toml and common.j2. The counts were one and one, respectively.
- fail: After atm-bd install installed hexide-bd-lite and hexide-bd-swarm, both declaring base hexide-bd, the base-provided common.j2 template remained in two repository copies, one under each profile.

## ANC-061

Anchor: When a repository contains .atm/roles/<role>.md, atm-bd instructions run for an agent whose role is <role> must include the text of that file.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally." / Rand 12:37: "the repo additions to role would also apply to role info for roles not defined in in the profile. i.e. publisher is not mentioned in any skills today, but his role is very important." / accepted proposal (arch-ai, 12:40 PT): Profile role file, one copy, harness-neutral: .atm-bd/<profile>/roles/<file>, written by atm-bd install. Repo role text for any roster role (including publisher): .atm/roles/<role>.md. Repo role text for one profile, used only while that profile's phase is active: .atm/roles/<profile>/<role>.md. atm-bd instructions reads all three. / Rand 12:40: "Accept"

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: When a repository provides a role file for a role, atm-bd in

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A3, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_instructions_includes_matching_repository_role configures a fixture agent with role publisher and writes the line Publish policy fixture to .atm/roles/publisher.md. It invokes atm-bd instructions for that agent and asserts that Publish policy fixture appears in the returned role text.
- fail: When an agent has the developer role, atm-bd instructions intentionally ignores the existing .atm/roles/developer.md file and omits its text from the result.

## ANC-062

Anchor: When two or more in-progress phases select the same role file, atm-bd instructions must include that role file's text only once in its output.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally."

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: When several in-progress phases select the same role file, a

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A3, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_instructions_same_role_once passed. In a fixture, two in-progress phases both selected the same developer role file. The test ran atm-bd instructions and verified that the unique text marker embedded in that file appeared exactly once in stdout.
- fail: With phase alpha and phase beta in progress and both selecting the same .atm-bd/demo/roles/dev.md file, atm-bd instructions emits that file’s full text twice, once for each phase.

## ANC-063

Anchor: The role text that atm-bd instructions prints for an agent must not depend on which harness (claude, codex or cursor) the agent runs in.

> Rand 11:52: "files like .claude/role/ <-- these are defined differently per profile. Also every role would need repo-specific extensions. I would also think roles are NOT harness specific." / Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally."

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: atm-bd instructions must print the same role text for the cl

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A3, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-7`: Governed by plan item A3 (role text); this sprint moves CLI helpers into core modules only, with no behavior change.

Fixtures:
- pass: With ATM_TEAM, ATM_IDENTITY, repository and active phases fixed, atm-bd instructions prints identical role text in Claude, Codex and Cursor. Test test_instructions_same_role_text_by_harness runs the command in each harness and compares its printed role text byte for byte.
- fail: For the same agent, repository and phase, the delivered atm-bd instructions appends a Cursor-only sentence to the role text. The command omits that sentence in Claude and Codex, so changing only the harness changes the printed role text.

## ANC-064

Anchor: When a repository contains .atm/roles/<role>.md, atm-bd instructions run for an agent whose role is <role> must include that file's text whether or not any phase is in progress.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally." / Rand 12:37: "the repo additions to role would also apply to role info for roles not defined in in the profile. i.e. publisher is not mentioned in any skills today, but his role is very important." / accepted proposal (arch-ai, 12:40 PT): Profile role file, one copy, harness-neutral: .atm-bd/<profile>/roles/<file>, written by atm-bd install. Repo role text for any roster role (including publisher): .atm/roles/<role>.md. Repo role text for one profile, used only while that profile's phase is active: .atm/roles/<profile>/<role>.md. atm-bd instructions reads all three. / Rand 12:40: "Accept"

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: repo text for all profiles

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A3, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_instructions_repo_role_is_independent_of_active_phase gives a fixture agent the publisher role and writes a unique line to .atm/roles/publisher.md. It runs atm-bd instructions once with a phase in progress and once with none in progress, holding all other inputs fixed. It asserts that the unique line appears in both outputs.
- fail: When a matching agent calls atm-bd instructions with no phase in progress, the command omits the contents of the existing matching .atm/roles/<role>.md file. With an in-progress phase it includes that file’s text.

## ANC-065

Anchor: atm-bd install must write each formula file that only one profile provides to .atm-bd/<profile>/formulas/ in the repository.

> Rand 13:12: "so regardless, we need to reduce the # of templates to a single set on repo at a minimum." / Rand 12:11: "we do not want any formulas, roles, outside of a directory structure that includes <profile> in path." / accepted proposal (arch-ai, 13:14 PT): The one set lives in .atm-bd/<profile>/formulas/ and .atm-bd/<profile>/templates/, written by atm-bd install with checksums. / Rand 13:15: "yes, anchor these decisions."

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: templates: formula folder per profile

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_install_writes_single_provider_formula passed. The fixture ran atm-bd install in a repository where only hexide-bd-swarm supplied dispatch.toml and verified that .atm-bd/hexide-bd-swarm/formulas/dispatch.toml existed afterward with the supplied contents.
- fail: Only profile hexide-bd-lite provides review.toml. atm-bd install writes it to .atm-bd/formulas/review.toml and never writes it to .atm-bd/hexide-bd-lite/formulas/ in the repository.

## ANC-066

Anchor: When a repository contains .atm/roles/<profile>/<role>.md, atm-bd instructions run for an agent whose role is <role> must include that file's text only while a phase of <profile> is in progress.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally." / Rand 12:37: "the repo additions to role would also apply to role info for roles not defined in in the profile. i.e. publisher is not mentioned in any skills today, but his role is very important." / accepted proposal (arch-ai, 12:40 PT): Profile role file, one copy, harness-neutral: .atm-bd/<profile>/roles/<file>, written by atm-bd install. Repo role text for any roster role (including publisher): .atm/roles/<role>.md. Repo role text for one profile, used only while that profile's phase is active: .atm/roles/<profile>/<role>.md. atm-bd instructions reads all three. / Rand 12:40: "Accept"

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: When a repository provides role text for one profile, atm-bd

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A3, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A3, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A3, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: For an agent with the publisher role, atm-bd instructions includes .atm/roles/lite/publisher.md during a lite phase and leaves it out when none is in progress. Test test_instructions_scopes_repo_role_by_profile compares command output with the same role and file present, first with the lite phase in progress and then with only an unrelated phase running.
- fail: For a publisher, the delivered atm-bd instructions prints .atm/roles/lite/publisher.md whenever lite is installed. It still prints that repository file when a swarm phase is running and there is no lite phase in progress.

## ANC-075

Anchor: atm-bd install must write each profile skill's SKILL.md into the skills folder of every supported harness (.claude/skills/, .codex/skills/, .cursor/skills/).

> 1. yes must duplicate  (Q: does each harness need its own SKILL.md in its own folder: .claude/skills/, .codex/skills/, .cursor/skills/?)

Said by Rand Lee, arch-ai session 2026-12-12 13:27 PT (file types), 2026-12-12. Status: locked. Version 1.

Summary: skills: SKILL.md per harness

Scope: changes how atm-bd installs, stores, resolves or runs profile files (skills, agents, references, hook and cron scripts, settings) in a repository

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_install_skill_markdown_for_all_harnesses builds a profile with train and verify skills and invokes atm-bd install in an empty test repository. For each of train and verify, it asserts that SKILL.md exists below that skill’s directory within .claude/skills/, .codex/skills/ and .cursor/skills/.
- fail: atm-bd install writes each profile skill’s SKILL.md to .claude/skills/ and .codex/skills/ only. It deliberately leaves every Cursor skill folder without the profile’s SKILL.md.

## ANC-076

Anchor: atm-bd install must write a copy of each profile agent file into an agents/ folder inside every supported harness folder (.claude/, .codex/ and .cursor/).

> 2. yes must duplicate  (Q: agent files .claude/agents/*.md, same question, the harness loads them)

Said by Rand Lee, arch-ai session 2026-12-12 13:27 PT (file types), 2026-12-12. Status: locked. Version 1.

Summary: agents: agent file per harness

Scope: changes how atm-bd installs, stores, resolves or runs profile files (skills, agents, references, hook and cron scripts, settings) in a repository

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_profile_agents_installed_for_all_harnesses passed. It invoked atm-bd install for a fixture profile whose only agent file was reviewer.md. It verified .claude/agents/reviewer.md, .codex/agents/reviewer.md, and .cursor/agents/reviewer.md were written with the supplied content.
- fail: atm-bd install writes the profile reviewer agent to .claude/agents/reviewer.md and .codex/agents/reviewer.md and explicitly skips writing the reviewer agent to .cursor/agents/.

## ANC-078

Anchor: Each hook or cron invocation must set its environment from the repository and team settings at the time of that call.

> 4. can we run from wheel? environment must be set per call from repo/team settings, but code should stay in wheel

Said by Rand Lee, arch-ai session 2026-12-12 13:27 PT (file types), 2026-12-12. Status: locked. Version 1.

Summary: scripts: env per call from settings

Scope: changes how atm-bd installs, stores, resolves or runs profile files (skills, agents, references, hook and cron scripts, settings) in a repository

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A7, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-1`: Governed by plan item A7, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A7, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A7, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: Every hook and cron invocation sets its environment from current repository and team settings. The integration test test_effective_env_per_invocation supplies distinct controlled values from each source, changes both settings between calls, and checks the environment presented to the hook and cron after each call.
- fail: The delivered installer captures repository and team settings once in an environment file. Later hook and cron invocations use that unchanged install snapshot, even when repository and team settings change before the call.

## ANC-079

Anchor: atm-bd install must consolidate each skill's reference files in the repository under .atm-bd/<profile>/ or .atm-bd/<profile-base>/.

> arch-ai 13:24 (question): "References: the extra docs a skill points to. These likely follow the template rule: one set in .atm-bd/<profile>/, named by path from SKILL.md." / Rand 13:27: "3. yes, consolidate in profile or profile-base"

Said by Rand Lee, arch-ai session 2026-12-12 13:27 PT (file types), 2026-12-12. Status: locked. Version 1.

Summary: references: one set in profile or base

Scope: changes how atm-bd installs, stores, resolves or runs profile files (skills, agents, references, hook and cron scripts, settings) in a repository

Fixtures:
- pass: test_install_one_skill_reference_set passed. It ran atm-bd install for fixture profile demo, whose skill supplies checklist.md and examples.md. After installation the repository inventory contained exactly one copy of each, at .atm-bd/demo/references/checklist.md and .atm-bd/demo/references/examples.md.
- fail: atm-bd install places copies of the same skill reference files under .claude/skills/audit/references/ and .codex/skills/audit/references/. It puts neither copy under the profile or profile base in .atm-bd/.

## ANC-085

Anchor: The [provider] settings (the GitHub commands) must be set once per repository, not in each phase file.

> arch-ai (question): "The phase file's [provider] block (GitHub commands) is probably per repo, not per phase." / Rand 13:35: "yes [provider] is per repo"

Said by Rand Lee, arch-ai session 2026-12-12 13:35 PT (settings), 2026-12-12. Status: locked. Version 1.

Summary: settings: [provider] per repo

Scope: changes where atm-bd settings are stored, how they are scoped or layered, or how hook, cron and agent environments are set

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-4`: [provider] settings are plan item A4; this sprint only makes an unreadable phase file refuse and adds one phase-scoped Bd read.

Fixtures:
- pass: test_two_phases_use_one_repository_provider_block configures a fixture repository with one [provider] block defining a distinctive GitHub command. It asserts both phase files lack that block, runs provider command resolution for each phase, and checks both select the one repository command.
- fail: The delivered config requires a [provider] GitHub command block in every phase file. Each phase supplies its own GitHub commands and the repository has no shared provider settings.

## ANC-091

Anchor: Repository overrides of profile settings must not work by atm-bd install merging hand edits of an installed profile file back into that file on reinstall.

> not what I want:  So the "override" is a hand-edited copy of a profile file that install merges back in. (arch-ai described: policy params live in .claude/skills/<profile>/policy.toml [params]; atm-bd install keeps the team's hand edits when it rewrites the file, plugins.py:32-40)

Said by Rand Lee, arch-ai session 2026-12-12 13:38 PT (settings), 2026-12-12. Status: locked. Version 1.

Summary: settings: no hand-edit merge overrides

Scope: changes where atm-bd settings are stored, how they are scoped or layered, or how hook, cron and agent environments are set

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A4, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: Repository overrides do not work by reinstall merging hand-edited installed profile settings. Test test_reinstall_does_not_merge_profile_edits adds a repository value directly to the old installed profile TOML, reinstalls the profile, and compares the reinstalled TOML to the distributed settings. The comparison confirms the hand edit was not merged back.
- fail: The delivered atm-bd reinstall reads the team's hand edits from the installed profile policy.toml and merges those values back into the replaced policy.toml, so edits to the installed copy act as repository overrides.

## ANC-092

Anchor: When atm-bd install upgrades a profile in a repository, it must check which of that profile's settings the repository overrides and list each overridden setting in its output.

> I am not too concerned w/ repos overriding anything.  checks for what is overidden should be done at upgrade time. (answering arch-ai: should each profile declare an allow-list of keys repos may override via sc-config accepts?)

Said by Rand Lee, arch-ai session 2026-12-12 13:40 PT (settings), 2026-12-12. Status: locked. Version 1.

Summary: settings: report overrides at upgrade

Scope: changes where atm-bd settings are stored, how they are scoped or layered, or how hook, cron and agent environments are set

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it does not touch install or upgrade.

Fixtures:
- pass: test_atm_bd_upgrade_lists_repo_overrides passed. It configured repository overrides for timeout and retries on an already installed profile, then ran atm-bd install to upgrade it. The assertions found both setting names in the override list in stdout.
- fail: While upgrading an installed profile with repository overrides to timeout and retries, atm-bd install checks the overrides but prints only "2 settings overridden". Its output omits the names of both overridden settings.

## ANC-093

Anchor: atm-bd must construct a profile from the class named by the repository setting implementation = "<module>:<Class>" in .atm-bd/<profile>/<profile>.toml when that setting is present, instead of the class from the installed package's entry point.

> yes, add this repo-level implementation setting. (accepting arch-ai 13:44: the repo's .atm-bd/<profile>/<profile>.toml names implementation = "<module>:<Class>"; the module may be a file the repo commits, e.g. under .atm-bd/<profile>/, holding a subclass of the profile; the upgrade reports it as an override (ANC-087); delete the setting and file once the fixed package is published)

Said by Rand Lee, arch-ai session 2026-12-12 13:46 PT (profile implementation), 2026-12-12. Status: locked. Version 1.

Summary: implementation: repo setting selects class

Scope: changes how atm-bd selects the class that implements a profile (plugins.specs/resolve, atm_bd.plugins entry points, repo profile settings)

Fixtures:
- pass: test_profile_override_precedence registered demo_pkg:PackageProfile as the installed entry point. The fixture wrote implementation = "fixture_profile:RepoProfile" in .atm-bd/demo/demo.toml and called plugins.resolve to construct the profile. Its assertion that the returned object is a RepoProfile passed.
- fail: Given implementation = "custom:RepoProfile" in .atm-bd/demo/demo.toml, plugins.resolve still constructs the installed entry-point class whenever that entry point is available. It constructs RepoProfile only when the installed entry point is missing.

## ANC-094

Anchor: The module named by a repository implementation setting may be a file committed in the repository under .atm-bd/<profile>/, and atm-bd must be able to import it from there.

> yes, add this repo-level implementation setting. (accepting arch-ai 13:44: the repo's .atm-bd/<profile>/<profile>.toml names implementation = "<module>:<Class>"; the module may be a file the repo commits, e.g. under .atm-bd/<profile>/, holding a subclass of the profile; the upgrade reports it as an override (ANC-087); delete the setting and file once the fixed package is published)

Said by Rand Lee, arch-ai session 2026-12-12 13:46 PT (profile implementation), 2026-12-12. Status: locked. Version 1.

Summary: implementation: repo module importable

Scope: changes how atm-bd selects the class that implements a profile (plugins.specs/resolve, atm_bd.plugins entry points, repo profile settings)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A5, outside phase r2's sprint scope; this sprint changes the A2 install layout only.

Fixtures:
- pass: test_repo_implementation_imports_committed_module creates a fixture repository, commits .atm-bd/demo/override.py with RepoProfile, and puts implementation = "override:RepoProfile" in demo’s repository profile settings. After invoking the profile resolver, it asserts RepoProfile was loaded and the imported module’s file is the committed .atm-bd/demo/override.py.
- fail: atm-bd cannot import a module from .atm-bd/<profile>/ even if that module is committed and named in the repository implementation setting. The resolver accepts only modules from installed packages.

## ANC-095

Anchor: When atm-bd install upgrades a profile in a repository that sets implementation for that profile, it must report the implementation setting as an override.

> yes, add this repo-level implementation setting. (accepting arch-ai 13:44: the repo's .atm-bd/<profile>/<profile>.toml names implementation = "<module>:<Class>"; the module may be a file the repo commits, e.g. under .atm-bd/<profile>/, holding a subclass of the profile; the upgrade reports it as an override (ANC-087); delete the setting and file once the fixed package is published)

Said by Rand Lee, arch-ai session 2026-12-12 13:46 PT (profile implementation), 2026-12-12. Status: locked. Version 1.

Summary: implementation: reported at upgrade

Scope: changes how atm-bd selects the class that implements a profile (plugins.specs/resolve, atm_bd.plugins entry points, repo profile settings)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A5, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.

Fixtures:
- pass: test_install_upgrade_shows_repo_implementation passed. It wrote implementation = "repo:Custom" to the repository profile configuration, upgraded the already installed demo profile with atm-bd install, and verified that stdout listed implementation under Overrides.
- fail: The repository sets implementation for profile demo. When atm-bd install upgrades demo, it selects the configured class but prints only the version upgrade and explicitly omits any mention of the implementation override.

## ANC-105

Anchor: atm-bd install must list the settings that '.local.' files in the repository override.

> Rand 14:01: "installer never touches '.local.'.  .local overrides should be listed  Installer will warn before overwriting and overwrite w/ --force (or equivalent)" (answering arch-ai 13:47: who owns what in .atm-bd/<profile>/ (install-written files vs the team's <profile>.toml, .local.toml, implementation module), and what install does at upgrade when an installed file's checksum no longer matches because it was hand-edited; today install replaces it and prints '<file> was edited locally; replaced.')

Said by Rand Lee, arch-ai session 2026-12-12 14:01 PT (design review item 5), 2026-12-12. Status: locked. Version 1.

Summary: install: lists .local overrides

Scope: changes how atm-bd install writes, overwrites or reports files and settings in a repository (.atm-bd/, harness folders, .local files, --force)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: atm-bd install enumerates each setting overridden by .local. files in the repository. Test test_install_prints_local_override_keys sets timeout and retry_limit in a repository .local.toml and asserts that the install output identifies both settings as overridden.
- fail: atm-bd install sees two settings overridden by .local.toml but reports only that file's path and a count of two. It deliberately omits the names of all overridden settings.

## ANC-106

Anchor: Before atm-bd install replaces an installed file that was edited after atm-bd install wrote it, atm-bd install must print a warning that names that file.

> Rand 14:01: "installer never touches '.local.'.  .local overrides should be listed  Installer will warn before overwriting and overwrite w/ --force (or equivalent)" (answering arch-ai 13:47: who owns what in .atm-bd/<profile>/ (install-written files vs the team's <profile>.toml, .local.toml, implementation module), and what install does at upgrade when an installed file's checksum no longer matches because it was hand-edited; today install replaces it and prints '<file> was edited locally; replaced.')

Said by Rand Lee, arch-ai session 2026-12-12 14:01 PT (design review item 5), 2026-12-12. Status: locked. Version 1.

Summary: install: warn before overwrite

Scope: changes how atm-bd install writes, overwrites or reports files and settings in a repository (.atm-bd/, harness folders, .local files, --force)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_force_install_prints_named_warning_before_replacement first installs flow.toml, then changes its contents. The test runs atm-bd install --force with controlled warning and replacement sinks that record calls in a shared list. It asserts that the warning naming flow.toml is recorded before the replacement write for flow.toml.
- fail: On a forced reinstall atm-bd install first replaces the locally edited installed file. It prints a warning naming that file only after writing the replacement and emits no warning beforehand.

## ANC-107

Anchor: When run with its force option (--force or an equivalent flag), atm-bd install must replace installed files that were edited after atm-bd install wrote them.

> Rand 14:01: "installer never touches '.local.'.  .local overrides should be listed  Installer will warn before overwriting and overwrite w/ --force (or equivalent)" (answering arch-ai 13:47: who owns what in .atm-bd/<profile>/ (install-written files vs the team's <profile>.toml, .local.toml, implementation module), and what install does at upgrade when an installed file's checksum no longer matches because it was hand-edited; today install replaces it and prints '<file> was edited locally; replaced.')

Said by Rand Lee, arch-ai session 2026-12-12 14:01 PT (design review item 5), 2026-12-12. Status: locked. Version 1.

Summary: install: force overwrites

Scope: changes how atm-bd install writes, overwrites or reports files and settings in a repository (.atm-bd/, harness folders, .local files, --force)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_force_replaces_modified_install_output passed. It ran atm-bd install to create review.j2, edited that file to contain a local marker, then ran atm-bd install --force. The resulting file contained the supplied package contents and the local marker was gone.
- fail: The repository edited a template that atm-bd install had written. Running atm-bd install --force skips the edited file and leaves the repository’s local edits intact.

## ANC-116

Anchor: A profile that has a profile-base must declare it with base = "<profile-base>" in its profile.toml.

> Rand 14:09 on arch-ai's profile-base proposal (Declaring: profile.toml gets base = "hexide-bd"; Install: writes the base to .atm-bd/hexide-bd/ once; Uninstall: keeps the base while any installed profile still names it; Lint: a file in both base and profile is a conflict): '* Declaring: `profile.toml` gets `base = "hexide-bd"`. ... * Install: writes the base when install OR upgrade.  all profiles using a shared base are upgraded together (i.e. you can not upgrade hexide-bd-lite and hexide-bd-swarm separately on computer or on repo.  You can install one on repo OR both.) * Uninstall:  agree * Lint:  agree'

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT, 2026-12-12. Status: locked. Version 1.

Summary: base: declared in profile.toml

Scope: changes how atm-bd declares, installs, upgrades, uninstalls or lints profiles and profile-bases

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6/H1, outside phase r2's sprint scope; this sprint changes the A2 install layout only.

Fixtures:
- pass: test_declared_profile_base_name_in_profile_toml inspects the fixture profile .atm-bd/hexide-bd-lite/profile.toml for a profile that uses the hexide-bd base. It parses the file and asserts the top-level base string equals "hexide-bd".
- fail: The delivered profiles use a profile-base inferred solely from the package folder name. Their profile.toml files deliberately omit the base key.

## ANC-117

Anchor: atm-bd must write the profile-base whenever it installs or upgrades a profile that uses that profile-base.

> Rand 14:09 on arch-ai's profile-base proposal (Declaring: profile.toml gets base = "hexide-bd"; Install: writes the base to .atm-bd/hexide-bd/ once; Uninstall: keeps the base while any installed profile still names it; Lint: a file in both base and profile is a conflict): '* Declaring: `profile.toml` gets `base = "hexide-bd"`. ... * Install: writes the base when install OR upgrade.  all profiles using a shared base are upgraded together (i.e. you can not upgrade hexide-bd-lite and hexide-bd-swarm separately on computer or on repo.  You can install one on repo OR both.) * Uninstall:  agree * Lint:  agree'

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT, 2026-12-12. Status: locked. Version 1.

Summary: base: written on install and upgrade

Scope: changes how atm-bd declares, installs, upgrades, uninstalls or lints profiles and profile-bases

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6/H1, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-5`: Governed by plan item A6/H1, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: atm-bd writes the specified profile-base whenever it installs or upgrades a profile that uses it. Test test_dependent_profile_writes_base runs an initial install and a subsequent upgrade of a dependent profile and verifies that each operation writes the base files for that operation's package version.
- fail: atm-bd writes a declared profile-base on initial install only. When a profile that uses that base is upgraded, the installer explicitly skips writing the base and leaves its old contents on disk.

## ANC-118

Anchor: atm-bd must upgrade all profiles that share a profile-base together and must not upgrade one of them separately, whether on a computer or in a repository.

> Rand 14:09 on arch-ai's profile-base proposal (Declaring: profile.toml gets base = "hexide-bd"; Install: writes the base to .atm-bd/hexide-bd/ once; Uninstall: keeps the base while any installed profile still names it; Lint: a file in both base and profile is a conflict): '* Declaring: `profile.toml` gets `base = "hexide-bd"`. ... * Install: writes the base when install OR upgrade.  all profiles using a shared base are upgraded together (i.e. you can not upgrade hexide-bd-lite and hexide-bd-swarm separately on computer or on repo.  You can install one on repo OR both.) * Uninstall:  agree * Lint:  agree'

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT, 2026-12-12. Status: locked. Version 1.

Summary: base: profiles upgraded together

Scope: changes how atm-bd declares, installs, upgrades, uninstalls or lints profiles and profile-bases

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A6/H1, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-5`: Governed by plan item A6/H1, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_shared_base_upgrade_group passed for both computer and repository upgrade paths. Each fixture installed demo-lite and demo-swarm with the same base at version 1. An upgrade request naming only demo-lite advanced both profiles to version 2 in the same operation, and the tests checked both final versions.
- fail: Both demo-lite and demo-swarm are installed in the repository and declare the same profile base. atm-bd upgrades demo-lite by itself and leaves demo-swarm at its previous version.

## ANC-119

Anchor: atm-bd install must allow a repository to have either one or several of the profiles that share a profile-base installed.

> Rand 14:09 on arch-ai's profile-base proposal (Declaring: profile.toml gets base = "hexide-bd"; Install: writes the base to .atm-bd/hexide-bd/ once; Uninstall: keeps the base while any installed profile still names it; Lint: a file in both base and profile is a conflict): '* Declaring: `profile.toml` gets `base = "hexide-bd"`. ... * Install: writes the base when install OR upgrade.  all profiles using a shared base are upgraded together (i.e. you can not upgrade hexide-bd-lite and hexide-bd-swarm separately on computer or on repo.  You can install one on repo OR both.) * Uninstall:  agree * Lint:  agree'

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT, 2026-12-12. Status: locked. Version 1.

Summary: base: install one or both

Scope: changes how atm-bd declares, installs, upgrades, uninstalls or lints profiles and profile-bases

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A4/A6, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-5`: Governed by plan item A4/A6, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-7`: Governed by plan items A4/A6; this sprint moves CLI helpers into core modules only, with no behavior change.

Fixtures:
- pass: test_install_one_or_both_shared_base_profiles passed. Its first fixture repository installed demo-lite alone and the installed-profile inventory listed only demo-lite. Its second fixture installed demo-lite and demo-swarm with atm-bd install and the inventory listed both profiles. Both profiles declare the same base.
- fail: When a repository requests atm-bd install demo-lite, the installer refuses unless demo-swarm is also selected because both profiles declare the same base.

## ANC-120

Anchor: When atm-bd uninstalls a profile, it must keep the files of that profile's profile-base while another installed profile in the repository declares the same profile-base.

> Rand 14:09 on arch-ai's profile-base proposal (Declaring: profile.toml gets base = "hexide-bd"; Install: writes the base to .atm-bd/hexide-bd/ once; Uninstall: keeps the base while any installed profile still names it; Lint: a file in both base and profile is a conflict): '* Declaring: `profile.toml` gets `base = "hexide-bd"`. ... * Install: writes the base when install OR upgrade.  all profiles using a shared base are upgraded together (i.e. you can not upgrade hexide-bd-lite and hexide-bd-swarm separately on computer or on repo.  You can install one on repo OR both.) * Uninstall:  agree * Lint:  agree'

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT, 2026-12-12. Status: locked. Version 1.

Summary: base: kept while named

Scope: changes how atm-bd declares, installs, upgrades, uninstalls or lints profiles and profile-bases

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Deferred at Rand's direction: there is no uninstall command, so ANC-120 is not exercised in this phase (plan A6).
- `abd-r2-2`: Deferred at Rand's direction: there is no uninstall command, so ANC-120 is not exercised in this phase (plan A6).
- `abd-r2-3`: Deferred at Rand's direction: there is no uninstall command, so ANC-120 is not exercised in this phase (plan A6).

Fixtures:
- pass: test_uninstall_keeps_base_files_for_remaining_profile installs lite and swarm in one fixture repository with profile.toml declarations of the same hexide-bd base. It snapshots all installed base files, uninstalls lite via atm-bd, checks swarm remains installed, and asserts that every base file from the snapshot remains with its original contents.
- fail: Uninstalling lite removes the shared hexide-bd base files even when swarm remains installed in the same repository and explicitly declares hexide-bd as its base.

## ANC-121

Anchor: A repository must contain only a single set of a profile's formula and template files, not one set per harness folder.

> Rand 13:12: "so regardless, we need to reduce the # of templates to a single set on repo at a minimum. I don't know how path would get resolved if templates were in wheel either." / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 13:12 PT (formulas/templates); re-recorded with fuller verbatim quote ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: templates: one set per repo

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-5`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: The installed repository contains a single set of the profile's formulas and templates for all harnesses. Test test_one_profile_asset_tree enumerates the installed formula and template paths and confirms the one shared set with no copies in any harness folder.
- fail: The installed repository contains a complete copy of the same profile's formula and template files under .claude, another under .codex, and another under .cursor. Those copies are byte identical but remain separate per-harness sets.

## ANC-122

Anchor: A profile's skill or agent files must call sc-compose with a template path relative to the repository root that names a template file in the repository.

> Rand 13:12: "so regardless, we need to reduce the # of templates to a single set on repo at a minimum." / Rand 13:14: "we need to call sc-compose from skills/agents w/ a template" / accepted proposal (arch-ai, 13:14 PT): Templates go in the repo as one set, and skills and agents call them by a path relative to the repo. / Rand 13:15: "yes, anchor these decisions." / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 13:14 PT (formulas/templates); re-recorded with fuller verbatim quote ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: templates: callable from skills/agents

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_profile_agent_uses_repo_template passed. It exercised the installed reviewer agent’s sc-compose command, verified that the template argument was .atm-bd/demo/templates/review.j2 relative to the repository root, confirmed the actual template was present in that repository, and rendered it successfully.
- fail: The profile’s reviewer agent calls sc-compose with the absolute template path /opt/demo-wheel/templates/review.j2. That template is in the installed wheel outside the repository and the agent does not name a repository file.

## ANC-123

Anchor: A profile's skill or agent files must call atm task assign with a template path relative to the repository root that names a template file in the repository.

> Rand 13:12: "so regardless, we need to reduce the # of templates to a single set on repo at a minimum." / Rand 13:14: "we need to call sc-compose from skills/agents w/ a template" / Rand 13:14: "same thing with 'atm task assign'" / accepted proposal (arch-ai, 13:14 PT): Templates go in the repo as one set, and skills and agents call them by a path relative to the repo. / Rand 13:15: "yes, anchor these decisions." / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 13:14 PT (formulas/templates); re-recorded with fuller verbatim quote ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: templates: callable by atm task assign

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2/A8, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A2/A8, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_profile_task_assign_points_to_repository_template reads the atm task assign examples in a fixture profile’s SKILL.md and agent file. It records the exact template argument .atm-bd/demo/templates/task.xml.j2 from both, checks it is relative, resolves it against the fixture repository root, and verifies that it names the expected template file inside that repository.
- fail: The profile skill and agent files run atm task assign with the absolute template path /tmp/profile-cache/task.xml.j2. That file exists only in a package cache outside the repository, and the calls never reference repository template files.

## ANC-124

Anchor: Formula and template files that atm-bd install writes under .atm-bd/ must be tracked by git in the repository so they can be committed.

> Rand 13:14: "ok, so if they land in a single folder, how is that folder resolved?" / accepted proposal (arch-ai, 13:14 PT): Commit the installed files under .atm-bd/<profile>/, and have tools resolve from the repo root. / Rand 13:15: "yes, anchor these decisions." / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 PT (formulas/templates); re-recorded with fuller verbatim quote ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: templates: committed

Scope: changes how atm-bd installs, stores or resolves formula or template files (atm-bd install, registry, HARNESS_DIRS, sc-compose pour paths, atm task assign template paths, atm-bd lint)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: All formula and template files written by atm-bd install under .atm-bd/ are tracked by git. Test test_installed_files_are_git_tracked compares every installed formula and template path reported by the installer to git ls-files and verifies that all of those paths are tracked.
- fail: atm-bd install writes formulas and templates under .atm-bd/. The repository deliberately ignores those paths and leaves all of those installed files untracked, so git does not include them in ordinary commits.

## ANC-125

Anchor: atm-bd install must not touch any '.local.' file: it must not write, overwrite or delete a file whose name contains '.local.'.

> Rand 14:01: "installer never touches '.local.'.  .local overrides should be listed  Installer will warn before overwriting and overwrite w/ --force (or equivalent)" (answering arch-ai 13:47: who owns what in .atm-bd/<profile>/ (install-written files vs the team's <profile>.toml, .local.toml, implementation module), and what install does at upgrade when an installed file's checksum no longer matches because it was hand-edited; today install replaces it and prints '<file> was edited locally; replaced.') / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 14:01 PT (design review item 5) ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: install: never touches .local

Scope: changes how atm-bd install writes, overwrites or reports files and settings in a repository (.atm-bd/, harness folders, .local files, --force)

Fixtures:
- pass: test_install_local_names_are_never_mutated passed. It traced file create, write and delete operations during atm-bd install --force in a fixture with an existing demo.local.toml and a packaged new.local.md candidate. No operation mutated a .local. filename. The existing file retained its original bytes and the new candidate did not appear.
- fail: With repository file demo.local.toml already present, atm-bd install --force overwrites it with packaged defaults.

## ANC-126

Anchor: atm-bd install must overwrite an installed file that was edited after installation only when run with --force or an equivalent option.

> Rand 14:01: "installer never touches '.local.'.  .local overrides should be listed  Installer will warn before overwriting and overwrite w/ --force (or equivalent)" (answering arch-ai 13:47: who owns what in .atm-bd/<profile>/ (install-written files vs the team's <profile>.toml, .local.toml, implementation module), and what install does at upgrade when an installed file's checksum no longer matches because it was hand-edited; today install replaces it and prints '<file> was edited locally; replaced.') / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 14:01 PT (design review item 5) ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: install: no overwrite without force

Scope: changes how atm-bd install writes, overwrites or reports files and settings in a repository (.atm-bd/, harness folders, .local files, --force)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_install_preserves_edit_without_force passed. It first ran atm-bd install to write review.j2, replaced its contents with a local marker, and then ran plain atm-bd install without a force option. The assertion that review.j2 still exactly matched the edited bytes passed.
- fail: The team edited review.j2 after atm-bd install wrote it. On a fresh invocation without --force or any equivalent option, atm-bd install overwrote review.j2 with package contents.

## ANC-127

Anchor: atm-bd install must not write a repository's quality-policy.md.

> quality-policy.md is a repo requirement maintained by the repo.  it is mandetory for quality-mgr based workflows. (context: atm-bd install prints '<file> was edited locally; replaced. Put repo-specific rules in quality-policy.md.', plugins.py:587) / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: quality-policy: install never writes

Scope: changes how atm-bd install treats quality-policy.md or how quality-mgr based workflows use it

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A2/A3, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_install_excludes_quality_policy_from_writes runs atm-bd install in two controlled repository fixtures, one with a repository-authored quality-policy.md and one without the file. It records installer write targets, asserts neither contains quality-policy.md, checks the existing file’s bytes remain the same, and checks the absent file was not created.
- fail: atm-bd install writes a default quality-policy.md into the repository whenever the file is absent, even though it leaves existing policies unchanged.

## ANC-128

Anchor: When a repository whose workflow uses the quality-mgr role has no quality-policy.md, atm-bd must print a warning that names the missing quality-policy.md.

> quality-policy.md is a repo requirement maintained by the repo.  it is mandetory for quality-mgr based workflows. / Rand 14:21: 'Note:  missing `quality-policy.md` should warn' / Rand 14:21: 'lock anchors' (Rand locked this anchor directly)

Said by Rand Lee, arch-ai session 2026-12-12 14:09 PT ; locked by Rand 2026-12-12 14:21 PT, 2026-12-12. Status: locked. Version 1.

Summary: quality-policy: missing file warns

Scope: changes how atm-bd install treats quality-policy.md or how quality-mgr based workflows use it

Fixtures:
- pass: atm-bd warns that quality-policy.md is missing when a repository using a quality-mgr workflow has no such file. Test test_quality_mgr_warns_missing_quality_policy selects that workflow, omits the file, and asserts the CLI warning output includes the literal filename quality-policy.md.
- fail: When a workflow uses quality-mgr and quality-policy.md is absent, atm-bd prints only the warning 'Repository policy unavailable.' The delivered warning intentionally omits the filename quality-policy.md.

## ANC-129

Anchor: Phase files .atm-bd/phase-<p>.toml must be tracked by git in the repository.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: phase files committed

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-4`: This sprint only reads the phase file and refuses when it is unreadable; whether phase files are tracked by git is plan item A4.

Fixtures:
- pass: test_repository_phase_config_is_tracked passed. The fixture’s only phase definition was build. Its Git inventory command git ls-files returned .atm-bd/phase-build.toml, and git show HEAD:.atm-bd/phase-build.toml showed the committed phase settings.
- fail: The change adds .atm-bd/phase-*.toml to the repository ignore rules and removes all matching phase files from Git tracking. Repositories now use those phase files only as untracked local configuration.

## ANC-130

Anchor: .atm-bd/installed.toml must be tracked by git in the repository.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: installed.toml committed

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: git ls-tree -r --name-only HEAD -- .atm-bd/installed.toml prints .atm-bd/installed.toml in the fixture repository. The output shows that the install record is present at that exact path in the delivered commit.
- fail: The delivered repository explicitly ignores .atm-bd/installed.toml. The file is kept only in the working tree and is never tracked by Git.

## ANC-131

Anchor: Profile definition settings (stages, hooks, templates, cron, close_types, roles, policy params) must come from the profile's package as defaults that a repository can override in .atm-bd/<profile>/<profile>.toml.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: profile definition defaults

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A4, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-4`: Profile definition settings and their overrides are plan item A4; this sprint only makes an unreadable phase file refuse and adds one phase-scoped Bd read.

Fixtures:
- pass: The profile definitions default to the profile package and can be overridden by the repository's .atm-bd/<profile>/<profile>.toml. Test test_package_defaults_and_repo_profile_toml loads the listed definition categories with package values, then supplies different settings in the repository profile TOML and verifies the repository values take effect.
- fail: The delivered loader always takes profile definition settings from a shipped package. It explicitly ignores .atm-bd/<profile>/<profile>.toml even if that file supplies overrides, so the repository cannot override packaged defaults there.

## ANC-132

Anchor: atm-bd must read team settings (default_team, identity, welcome message, roster max_tasks) from .atm.toml and the ATM roster and must not store them in its own files.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: team settings stay with ATM

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A4, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_team_settings_source_and_no_persistence passed. The fixture set default_team, identity, and welcome message in .atm.toml and max_tasks in the ATM roster. It verified atm-bd read those four fixture values and scanned its output file inventory to confirm no atm-bd file stored any of them.
- fail: The delivered code reads .atm.toml and the ATM roster, then stores copies of default_team, identity, welcome message and roster max_tasks in the new atm-bd-owned .atm-bd/team-cache.toml.

## ANC-133

Anchor: atm-bd must take ATM_IDENTITY, ATM_TEAM and the task scratch and worktree paths only from the process environment and must not store them in any file.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: agent env stays env

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A4, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-4`: Not touched: this sprint only makes an unreadable phase file refuse with a remedy and adds one phase-scoped Bd read; it does not change where identity, team or paths come from.

Fixtures:
- pass: test_atm_bd_runtime_context_is_process_environment_only runs atm-bd with distinct fixture values for ATM_IDENTITY, ATM_TEAM and task scratch and worktree paths. A controlled environment reader and filesystem record access. The assertions verify the four resolved values are read only from the supplied process environment and that no file write stores any of the four.
- fail: When ATM_TEAM is missing from the process environment, atm-bd reads the team from a phase file. It also saves the current task worktree path in its local status file.

## ANC-134

Anchor: The phase cron schedule must be a setting with a global default value, not a value fixed in code.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: cron schedule is a setting

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-2`: Governed by plan item A4, outside phase r2's sprint scope; this sprint changes the A2 install layout only.

Fixtures:
- pass: The phase cron uses a schedule setting with a global default and does not force a fixed schedule. Test test_configurable_phase_cron_schedule captures the schedule passed to the scheduler for a supplied value and for an empty settings input, and checks the supplied schedule and global default respectively.
- fail: The delivered phase cron always uses a schedule fixed in code. It ignores any configured phase cron schedule, and the settings layer has no global default for that schedule.

## ANC-135

Anchor: .atm-bd/python must hold a per-machine interpreter path and must not be tracked by git.

> Rand 14:25 answering arch-ai's settings table: '1. committed 2. committed 3. yes 4. yes 5. yes ATM_TEAM is actual variable.  I don't know about TMPDIR,not something I pay attention to 6. cron absolutely should be a setting.  global (default). ... 7. yes' (rows: 1 phase file .atm-bd/phase-<p>.toml committed or local?; 2 install record .atm-bd/installed.toml committed?; 3 profile definition settings all package defaults overridable through .atm-bd/<profile>/<profile>.toml?; 4 team settings .atm.toml and ATM roster left with ATM?; 5 environment variables (ATM_IDENTITY, ATM_TEAM, task scratch/worktree paths) left as environment only?; 6 hard-coded values to become settings, cron schedule every minute; 7 interpreter .atm-bd/python gitignored, keep per machine?)

Said by Rand Lee, arch-ai session 2026-12-12 14:25 PT (settings groups); Rand locks via 14:21 'lock anchors', 2026-12-12. Status: retired. Version 2. Superseded by G7: per-version environments under `~/.local/share/atm-bd/venvs/` retain the machine-local, untracked interpreter intent. Rand approved 2026-12-13 20:50 PT; arch-ai message `01M9SE6VS02M9Z3TGGH8YSZVDX`.

Summary: settings: interpreter per machine

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted (phase files, installed.toml, profile.toml, .atm.toml, environment, cron schedule, .atm-bd/python)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-3`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: test_python_path_is_machine_local passed. It configured the fixture machine’s Python executable to /home/fixture/env/bin/python and verified atm-bd wrote that exact path into .atm-bd/python. It then verified that git ls-files did not list .atm-bd/python and git check-ignore did.
- fail: The delivered change commits .atm-bd/python to the repository with /home/dev/env/bin/python as the shared interpreter path for all machines.

## ANC-137

Anchor: When atm-bd install installs or upgrades a profile, it must register the installed package's template folders with sc-compose through a drop-in, so those templates need no copy in the repository.

> if we add drop-in (which we could do now), we could add the wheel when it was installed so templates could be removed from repo.  we should probably allow an on-template repo to 'override the wheel' so teams wouldn't get stranded w/ broken code.

Said by Rand Lee, arch-ai session 2026-12-12 15:13 PT (sc-compose drop-ins); Rand locks per 14:21, 2026-12-12. Status: locked. Version 1.

Summary: templates: install registers wheel drop-in

Scope: changes where profile templates live and how sc-compose finds them (atm-bd install, sc-compose drop-ins, repo template overrides)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A8, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Drop-ins are plan item A8, which waits for the sc-compose release; until then ANC-140 requires repo copies, which this sprint keeps.
- `abd-r2-3`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_install_and_upgrade_register_package_templates passed. It ran atm-bd install for initial setup and for an upgrade. In both cases the fixture found a sc-compose drop-in naming the installed package’s template directories and verified sc-compose rendered a template from them while the repository contained no copy.
- fail: For a profile upgrade, atm-bd install explicitly skips registering the installed package’s template directories. sc-compose can render that profile’s templates only from copies in the repository.

## ANC-138

Anchor: When a repository contains a template with the same name as a template in the installed package, sc-compose must use the repository's template.

> if we add drop-in (which we could do now), we could add the wheel when it was installed so templates could be removed from repo.  we should probably allow an on-template repo to 'override the wheel' so teams wouldn't get stranded w/ broken code.

Said by Rand Lee, arch-ai session 2026-12-12 15:13 PT (sc-compose drop-ins); Rand locks per 14:21, 2026-12-12. Status: locked. Version 1.

Summary: templates: repo template overrides wheel

Scope: changes where profile templates live and how sc-compose finds them (atm-bd install, sc-compose drop-ins, repo template overrides)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A8, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A8, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_sc_compose_prefers_repository_template installs a fixture package exposing task.xml.j2 with marker PACKAGE_BODY and adds a repository template with the same name and marker REPO_BODY. It invokes sc-compose render for task.xml.j2 from that repository and asserts that the output contains REPO_BODY.
- fail: Both the repository and installed package have a template named task.xml.j2. sc-compose resolves that name to the installed package’s template and renders it instead of the repository template.

## ANC-139

Anchor: Formula and template files that are rendered by the sc-compose CLI or the sc-compose Python package may be referenced from the installed profile package instead of a repository copy.

> anything that sc-compose cli or wheel uses can move.  Don't remove anything from repo until sc-compose is tested post release.  you can add drop-in and the ANC-138 override logic now. (answering arch-ai: do formulas move to the package the same way, and do atm task assign templates stay in the repo, since drop-ins don't reach ATM?)

Said by Rand Lee, arch-ai session 2026-12-12 15:14 PT (sc-compose drop-ins); Rand locks per 14:21, 2026-12-12. Status: locked. Version 1.

Summary: templates: sc-compose files may move to wheel

Scope: changes where profile templates and formulas live and how sc-compose finds them (atm-bd install, sc-compose drop-ins, repo template overrides)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A8, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A8, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.
- `abd-r2-7`: Governed by plan item A8; this sprint moves CLI helpers into core modules only, with no behavior change.

Fixtures:
- pass: Formula and template files rendered by sc-compose can be referenced directly from the installed profile package. Test test_render_resolves_installed_profile_package runs the CLI and Python renderer against the installed profile and asserts both can render the formula and template without repository copies in the fixture.
- fail: The delivered profile lookup policy rejects all installed-profile-package references for any formula or template rendered by the sc-compose CLI or Python package. It explicitly requires a repository copy for every such file before either renderer can use it.

## ANC-140

Anchor: atm-bd install must keep writing repository copies of formula and template files until sc-compose's drop-in support has been tested after its release.

> anything that sc-compose cli or wheel uses can move.  Don't remove anything from repo until sc-compose is tested post release.  you can add drop-in and the ANC-138 override logic now. (answering arch-ai: do formulas move to the package the same way, and do atm task assign templates stay in the repo, since drop-ins don't reach ATM?)

Said by Rand Lee, arch-ai session 2026-12-12 15:14 PT (sc-compose drop-ins); Rand locks per 14:21, 2026-12-12. Status: locked. Version 1.

Summary: templates: keep repo copies until tested

Scope: changes where profile templates and formulas live and how sc-compose finds them (atm-bd install, sc-compose drop-ins, repo template overrides)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-1`: Governed by plan item A8, outside phase r2's sprint scope; this sprint writes the A2 and A6 records only.
- `abd-r2-2`: Governed by plan item A8, outside phase r2's sprint scope; this sprint changes the A2 install layout only.
- `abd-r2-3`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A8, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_install_keeps_repo_copies_until_release_test passed. The fixture held sc-compose drop-in support in a released but post-release-untested state, ran atm-bd install in a scratch repository, and verified the profile’s formula and template copies were both written to the repository.
- fail: The work disables atm-bd install’s repository writes of formulas and templates. It tested the new drop-in resolver on an unreleased sc-compose build, and the release had not occurred when those copy writes were disabled.

## ANC-141

Anchor: The atm-bd timeouts for ATM commands, phase start and stop, and subprocess calls must be settings with global default values, not values fixed in code.

> Rand 14:25: 'can we make the timeouts settings?' / Rand 15:19 asked arch-ai to stop sending him decisions ('why are there endless decisions for me pending...'); arch-ai decided 'Timeouts become settings with global defaults, the same as the cron schedule'

Said by Rand Lee, arch-ai decision 2026-12-12 15:19 PT at Rand's direction; locked per Rand 14:21 'lock anchors', 2026-12-12. Status: locked. Version 1.

Summary: settings: timeouts are settings

Scope: changes where atm-bd settings are stored, committed, scoped or defaulted

Fixtures:
- pass: test_atm_bd_timeouts_use_settings_and_global_defaults drives ATM commands, phase start, phase stop and subprocess calls through a controlled adapter that records timeout arguments. For each operation it checks the argument equals the global default when no setting is supplied and equals the supplied setting in a second run.
- fail: ATM command and phase-start timeouts use configurable settings, but the delivered phase-stop code and subprocess calls still use fixed numeric timeout constants and ignore settings.

## ANC-143

Anchor: No atm-bd or profile command may read every bead in the beads database; each bd query must be limited to the beads of the phase or bead it is working on.

> you don't fucking query all beads in the database, we learned that months ago (re abd-ho4y: atm-bd 0.25.14 start ran one bd show over all 1,609 beads in the shared Dolt database and timed out)

Said by Rand Lee, arch-ai session 2026-12-12 16:06 PT (abd-ho4y), 2026-12-12. Status: locked. Version 1.

Summary: bd: never query all beads

Scope: changes how atm-bd or a profile reads beads from bd (bd show, bd list, bd query, start, verify, cron, queues, console)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-6`: Governed by plan item A5/A7, outside phase r2's sprint scope; this sprint deletes unused Rust types only.
- `abd-r2-5`: Governed by plan item A5/A7, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_verify_bd_queries_are_phase_scoped passed. In a shared fixture database with alpha and beta phase beads, the trace captured every bd invocation by verify for alpha. Each bd list passed an alpha phase filter, and a targeted bd show named only the current alpha bead. The assertions confirmed no read retrieved a beta bead.
- fail: On start, atm-bd calls bd list without a phase or bead restriction and retrieves every bead in the shared database. Its Python code then discards the beads from other phases.

## ANC-144

Anchor: A bd query for a phase's beads must select the beads labeled with that phase and exclude beads labeled anchor.

> I can tell you it must filter on phase plus filter out anchors.  well known query that was most likely in the common call that got replaced by direct sc-compose call

Said by Rand Lee, arch-ai session 2026-12-12 16:08 PT (abd-ho4y), 2026-12-12. Status: locked. Version 1.

Summary: bd: phase filter excludes anchors

Scope: changes how atm-bd or a profile reads beads from bd (bd show, bd list, start, verify, cron, queues, console, phase collect)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-6`: Governed by plan item A5, outside phase r2's sprint scope; this sprint deletes unused Rust types only.
- `abd-r2-3`: Governed by plan item A5, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.

Fixtures:
- pass: The bd query for a phase's beads returns only beads labeled for the requested phase, excluding any labeled anchor. Test test_phase_query_excludes_anchors feeds a requested-phase task, a requested-phase anchor, an unrelated-phase task, and an unlabelled task and verifies that only the requested-phase task appears.
- fail: The delivered bd query for phase beads filters on the requested phase label but explicitly returns every matching bead even when it also carries the anchor label. The query has no anchor exclusion.

## ANC-145

Anchor: Every 'bd list' call in atm-bd and its profiles must go through one shared function; no other code may invoke 'bd list' directly.

> everything that is doing 'bd list' needs to go through a single call.

Said by Rand Lee, arch-ai session 2026-12-12 16:09 PT (abd-ho4y), 2026-12-12. Status: locked. Version 1.

Summary: bd: single bd list call

Scope: changes how atm-bd or a profile reads beads from bd (bd list callers in atm-bd and profile packages)

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-7`: Governed by plan item A5/A7, outside phase r2's sprint scope; this sprint moves CLI helpers into core modules only, with no behavior change.
- `abd-r2-3`: Governed by plan item A5/A7, outside phase r2's sprint scope; this sprint adds profile-bases (A6) only.
- `abd-r2-5`: Governed by plan item A5/A7, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_bd_list_single_shared_function passed. It inspected bd list call sites across atm-bd and all installed fixture profile packages, traced their calls to shared_list in bead_reads.py, and verified that shared_list is the only function that directly launches bd list.
- fail: The delivered atm-bd code normally calls shared_list. The demo profile instead runs bd list as a subprocess directly from cron.py without calling shared_list.

## ANC-146

Anchor: A repository must contain exactly one copy of each role file: at .atm-bd/<profile>/roles/<file> for a role file one profile provides, or at .atm-bd/<profile-base>/roles/<file> for a role file shared through a profile-base.

> Rand 12:11: 'we do not want any formulas, roles, outside of a directory structure that includes <profile> in path. Note: I think we should consider supporting profile-bases. i.e. files shared between profiles i.e. hexide-bd is a profile-base (not a end-user profile), but it is installed and files would live there shared by hexide-bd-lite and hexide-bd-swarm' / Rand 13:15 accepted profile-bases ('yes, anchor these decisions')

Said by Rand Lee, replaces ANC-060 to cover profile-bases (arch-hex finding 36, 2026-12-13); locked per Rand 14:21, 2026-12-12. Status: locked. Version 1.

Summary: roles: one copy, profile or base folder

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, roles.toml, role_files)

Fixtures:
- pass: test_install_writes_one_role_copy_per_owner installs lite and swarm in a clean fixture repository. Both share one base role and each has one profile-only role. The test collects every installed role file across the repository and asserts the list contains exactly .atm-bd/lite/roles/lite-only.md, .atm-bd/swarm/roles/swarm-only.md and .atm-bd/hexide-bd/roles/shared.md.
- fail: The delivered installer puts the same single-profile role file in both .claude/roles/ and .codex/roles/. The repository contains both copies and has no .atm-bd/<profile>/roles/<file> copy.

## ANC-147

Anchor: atm-bd must not shorten the timeout of a bd call in order to fail fast; a bd call is made fast by limiting the beads it reads, not by lowering its timeout.

> i did not change the rule to 10 seconds.  i had arch-hex evaluate calls that were expected to return in < 10 seconds.  i do not want to fail fast.  I have repeatidly told the danger of 'fail fast'

Said by Rand Lee, arch-ai session 2026-12-12 16:38 PT (abd-ho4y review), 2026-12-12. Status: locked. Version 1.

Summary: bd: no fail-fast timeouts

Scope: changes bd call timeouts or how atm-bd and profiles read beads from bd

Excluded from (not judged; the cell passes as `excluded`):
- `abd-r2-5`: Governed by plan item A4, outside phase r2's sprint scope; this sprint adds --exclude-label anchor to three agent templates only.

Fixtures:
- pass: test_bd_scope_changes_keep_timeout passed. It captured bd arguments before and after the atm-bd change. The updated command passed the working phase filter and returned only the fixture’s relevant beads. The subprocess timeout argument matched the baseline value.
- fail: atm-bd keeps its broad bd list read and lowers the subprocess timeout from 60 seconds to 10 seconds specifically so slow reads fail fast.

## ANC-148

Anchor: atm-bd prereleases exist for hexide-bd to build and test against, and for atm-bd to verify atm-bd-lite under actual phase conditions; a prerelease is not a release gate.

> i could give a shit about prerelease / prerelease is just to build something hexide-bd (what we actually want to use) can be ready 2 minutes after wheel lands

Said by Rand Lee, arch-ai session 2026-12-12 19:43-19:44 PT, 2026-12-12. Status: locked. Version 2.

Summary: prerelease: lets hexide-bd build ahead

Scope: changes how atm-bd prereleases are produced or used by hexide-bd

Excluded from (not judged; the cell passes as `excluded`):
- `abd-rp-1.group-dev`: rp-1 changes no prerelease production, consumption, or release-gate behavior; it only cites ANC-148 as a constraint that no prerelease becomes a release gate.

Beads: anchor `abd-o3y3`, plan questions `abd-o3y3.1`, dev questions `abd-o3y3.2`

## ANC-149

Anchor: A cancelled phase's report must document the work completed and issues encountered, including why.

> Cancelling a phase is NO EXCUSE to not generate the report. The phase-report is the only documentation of what work was done in the phase and what issues were encountered and why.

Said by Rand Lee, arch-ai relay at 2026-12-13 09:43 PT, 2026-12-13. Status: locked. Version 3.

Summary: Cancelled phase reports document work and issues

Scope: phase report generation for cancelled phases

Deterministic check to pair with the development gate: Cancel a phase with completed and failed work; inspect its report for the completed work, encountered issues, and reasons.

Beads: anchor `abd-hqjk`, plan questions `abd-hqjk.1`, dev questions `abd-hqjk.2`

Fixtures:
- pass: The cancellation handler generates a phase report recording the completed work, encountered issues, and their reasons, and a regression test verifies those fields in the generated report.
- fail: The cancellation report says only that the phase was cancelled and omits the completed work and encountered issues.
