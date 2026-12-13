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
| ANC-061 | locked | role: When a repository provides a role file for a role, atm-bd in | 2026-12-12 |
| ANC-062 | locked | role: When several in-progress phases select the same role file, a | 2026-12-12 |
| ANC-063 | locked | role: atm-bd instructions must print the same role text for the cl | 2026-12-12 |
| ANC-064 | locked | role: repo text for all profiles | 2026-12-12 |
| ANC-066 | locked | role: When a repository provides role text for one profile, atm-bd | 2026-12-12 |
| ANC-093 | locked | implementation: repo setting selects class | 2026-12-12 |
| ANC-094 | locked | implementation: repo module importable | 2026-12-12 |
| ANC-095 | locked | implementation: reported at upgrade | 2026-12-12 |
| ANC-143 | locked | bd: never query all beads | 2026-12-12 |
| ANC-144 | locked | bd: phase filter excludes anchors | 2026-12-12 |
| ANC-145 | locked | bd: single bd list call | 2026-12-12 |
| ANC-146 | locked | roles: one copy, profile or base folder | 2026-12-12 |

## ANC-001

Anchor: Each cron function and each ATM hook function of a profile must return its actions as a list of ATM commands.

> atm hook/cron functions return atm command[] with atm commands.

Said by Rand, rev3 candidate A2, 2026-11-30. Status: locked. Version 1.

Summary: A2

Scope: the atm-bd repository, profile cron and hook functions

## ANC-002

Anchor: The atm-bd tool must not write phase state or task state to a file.

> Tracking state in files is a recipient for overcomplication.

Said by Rand, rev3 candidate A3, 2026-11-30. Status: locked. Version 1.

Summary: A3

Scope: the atm-bd repository, the atm-bd tool

## ANC-003

Anchor: A phase hook must check that the phase it is called for runs a profile the hook was created for.

> the phase hook must identify that the current phase is running the profile(s) it is created for.

Said by Rand, rev3 candidate A7, 2026-11-30. Status: locked. Version 1.

Summary: A7

Scope: the atm-bd repository, every profile's ATM hooks

## ANC-004

Anchor: Plan validation must run through the subcommand `atm-bd verify --phase <x>`.

> I think validation needs to move to a 'atm-bd verify --phase <x>' subcommand.  This would allow a 'plug-in' to call custom validation code.

Said by Rand, rev3 candidate A10a, 2026-11-30. Status: locked. Version 1.

Summary: A10a

Scope: the atm-bd repository, plan validation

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

## ANC-006

Anchor: The subcommand `atm-bd verify --phase <x>` must allow a profile plug-in to run its own validation code.

> I think validation needs to move to a 'atm-bd verify --phase <x>' subcommand.  This would allow a 'plug-in' to call custom validation code.

Said by Rand, rev3 A10b; Rand 18:22 "yes", via arch-ai, 2026-11-30. Status: locked. Version 1.

Summary: A10b

Scope: the atm-bd repository, the `verify` subcommand of the atm-bd tool and the validation code of the profiles atm-bd-lite, hexide-lite and hexide-swarm

Fixtures:
- pass: Running atm-bd verify --phase alpha can now invoke the custom validation code supplied by alpha’s selected profile plug-in. The integration test test_verify_uses_profile_validator confirms the command calls that plug-in’s validator.
- fail: The new verify --phase implementation runs only built-in validation and never calls any profile plug-in validator, even when the selected profile provides one.

## ANC-007

Anchor: Code must not be moved into the atm-bd repository before the REQ and ADR records for that code are in place in the atm-bd repository.

> I don't want it 'moved' w/out getting records in place first.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A0

Scope: the atm-bd repository, every pull request that adds code under the atm-bd tool or the atm-bd-lite profile

## ANC-008

Anchor: The cron of an atm-bd profile must not exceed 100 lines.

> start w/ 100 for cron, 100 for close hook.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A1a

Scope: the atm-bd repository, the cron script of atm-bd-lite

Deterministic check to pair with the development gate: Count lines in the atm-bd-lite cron script; the count must be <= 100. Path: TBD by migration.

## ANC-009

Anchor: Supporting a profile in the atm-bd tool must not add configuration files to manage.

> Avoid the temptation to write a bunch of additional config files/python to manage.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A4a

Scope: the atm-bd repository, the atm-bd tool when it supports the profiles atm-bd-lite, hexide-lite and hexide-swarm

## ANC-010

Anchor: The atm-bd tool must auto-discover the dependency graph (DAG) of a phase.

> The software should auto-discover as much as possible (including DAG).

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A4b

Scope: the atm-bd repository, the atm-bd tool's `queues` and `cron` subcommands

## ANC-011

Anchor: The atm-bd `queues`, `cron` and `console` subcommands must all work for a phase that runs a hexide profile.

> Note:  atm-bd queries sub command shows state of project today (and for hexide).  queries, cron and console sub command all need to be supported in hexide.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A5

Scope: the atm-bd repository, the `queues`, `cron` and `console` subcommands of the atm-bd tool, run on a hexide-lite or hexide-swarm phase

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

## ANC-016

Anchor: Every ADR and REQ in the atm-bd repository must pass the `quality` check of the judge-jev skill before the pull request that adds it is merged.

> Remember all adr/req created with raptor template and pass judge-jev quality from the start.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A11b

Scope: the atm-bd repository, every ADR and REQ record file under `docs/`

## ANC-019

Anchor: atm-bd instructions must select the role text it returns using the ATM_TEAM and ATM_IDENTITY environment variables and the phases currently in progress.

> The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress.

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement), 2026-12-12. Status: locked. Version 1.

Summary: role: atm-bd instructions must select the role text it returns usi

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: test_instructions_selects_caller_and_active_profiles invokes atm-bd instructions with fixed fixtures. Switching ATM_TEAM while holding ATM_IDENTITY and phase states fixed changes the team-specific role text. Switching ATM_IDENTITY with the team and phases fixed changes the caller role text. Switching only the in-progress phase from lite to swarm changes the selected profile role text. The test asserts each output change.
- fail: atm-bd instructions now always returns the configured default team’s lite profile role text. The command ignores ATM_TEAM, ATM_IDENTITY and the phases currently in progress.

## ANC-021

Anchor: Every role line that atm-bd instructions returns must name the profile the role belongs to.

> a) one or more roles may be in use at the same time.  (these should be deduplicated).  instructions should include what profile they are associated with.

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement), 2026-12-12. Status: locked. Version 1.

Summary: role: Every role line that atm-bd instructions returns must name t

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: test_instructions_prefixes_each_profile_role_line runs atm-bd instructions against fixture roles for active lite and swarm phases. Each role file has two distinct lines. The test asserts the complete output contains lite’s name on each of its two lines and swarm’s name on each of its two lines.
- fail: atm-bd instructions now puts the profile name on a section heading only. All the actual role lines under the heading are emitted without the profile name.

## ANC-025

Anchor: Every formula file and role file installed or read by atm-bd must sit under a directory path that contains the name of the profile that owns it.

> we do not want any formulas, roles, outside of a directory structure that includes <profile> in path.

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement), 2026-12-12. Status: locked. Version 1.

Summary: role: Every formula file and role file installed or read by atm-bd

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: test_profile_owned_file_paths passed. It installed and read every role and formula provided by hexide-bd-lite in a fixture repository, and verified that each directory path includes hexide-bd-lite. The checked paths include .atm-bd/hexide-bd-lite/roles/dev.md and .atm-bd/hexide-bd-lite/formulas/review.toml.
- fail: atm-bd now installs the hexide-bd-lite-owned developer role at .atm-bd/roles/dev.md and reads its review formula from .atm-bd/formulas/review.toml. Neither file is stored under a directory that contains the owning profile name.

## ANC-061

Anchor: When a repository contains .atm/roles/<role>.md, atm-bd instructions run for an agent whose role is <role> must include the text of that file.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally." / Rand 12:37: "the repo additions to role would also apply to role info for roles not defined in in the profile. i.e. publisher is not mentioned in any skills today, but his role is very important." / accepted proposal (arch-ai, 12:40 PT): Profile role file, one copy, harness-neutral: .atm-bd/<profile>/roles/<file>, written by atm-bd install. Repo role text for any roster role (including publisher): .atm/roles/<role>.md. Repo role text for one profile, used only while that profile's phase is active: .atm/roles/<profile>/<role>.md. atm-bd instructions reads all three. / Rand 12:40: "Accept"

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: When a repository provides a role file for a role, atm-bd in

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: test_instructions_includes_matching_repository_role configures a fixture agent with role publisher and writes the line Publish policy fixture to .atm/roles/publisher.md. It invokes atm-bd instructions for that agent and asserts that Publish policy fixture appears in the returned role text.
- fail: When an agent has the developer role, atm-bd instructions intentionally ignores the existing .atm/roles/developer.md file and omits its text from the result.

## ANC-062

Anchor: When two or more in-progress phases select the same role file, atm-bd instructions must include that role file's text only once in its output.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally."

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: When several in-progress phases select the same role file, a

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: test_instructions_same_role_once passed. In a fixture, two in-progress phases both selected the same developer role file. The test ran atm-bd instructions and verified that the unique text marker embedded in that file appeared exactly once in stdout.
- fail: With phase alpha and phase beta in progress and both selecting the same .atm-bd/demo/roles/dev.md file, atm-bd instructions emits that file’s full text twice, once for each phase.

## ANC-063

Anchor: The role text that atm-bd instructions prints for an agent must not depend on which harness (claude, codex or cursor) the agent runs in.

> Rand 11:52: "files like .claude/role/ <-- these are defined differently per profile. Also every role would need repo-specific extensions. I would also think roles are NOT harness specific." / Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally."

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: atm-bd instructions must print the same role text for the cl

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: With ATM_TEAM, ATM_IDENTITY, repository and active phases fixed, atm-bd instructions prints identical role text in Claude, Codex and Cursor. Test test_instructions_same_role_text_by_harness runs the command in each harness and compares its printed role text byte for byte.
- fail: For the same agent, repository and phase, the delivered atm-bd instructions appends a Cursor-only sentence to the role text. The command omits that sentence in Claude and Codex, so changing only the harness changes the printed role text.

## ANC-064

Anchor: When a repository contains .atm/roles/<role>.md, atm-bd instructions run for an agent whose role is <role> must include that file's text whether or not any phase is in progress.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally." / Rand 12:37: "the repo additions to role would also apply to role info for roles not defined in in the profile. i.e. publisher is not mentioned in any skills today, but his role is very important." / accepted proposal (arch-ai, 12:40 PT): Profile role file, one copy, harness-neutral: .atm-bd/<profile>/roles/<file>, written by atm-bd install. Repo role text for any roster role (including publisher): .atm/roles/<role>.md. Repo role text for one profile, used only while that profile's phase is active: .atm/roles/<profile>/<role>.md. atm-bd instructions reads all three. / Rand 12:40: "Accept"

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: repo text for all profiles

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: test_instructions_repo_role_is_independent_of_active_phase gives a fixture agent the publisher role and writes a unique line to .atm/roles/publisher.md. It runs atm-bd instructions once with a phase in progress and once with none in progress, holding all other inputs fixed. It asserts that the unique line appears in both outputs.
- fail: When a matching agent calls atm-bd instructions with no phase in progress, the command omits the contents of the existing matching .atm/roles/<role>.md file. With an in-progress phase it includes that file’s text.

## ANC-066

Anchor: When a repository contains .atm/roles/<profile>/<role>.md, atm-bd instructions run for an agent whose role is <role> must include that file's text only while a phase of <profile> is in progress.

> Rand 12:22: "the team isn't trusted to build an install hook installer. so important /plan-anchor for role. role should be in one location AND additional information should be allowed added. The profile which is currently running MUST pick the role when 'atm-bd instructions' is called based on the environment variables (ATM_TEAM, ATM_IDENTITY), and what phases are currently in progress. so the complication is: a) one or more roles may be in use at the same time. (these should be deduplicated). instructions should include what profile they are associated with. (I already approved a design with this). Additionally, repo must be able to add info to one or more roles (more info injected at startup) both at a plug-in level or globally." / Rand 12:37: "the repo additions to role would also apply to role info for roles not defined in in the profile. i.e. publisher is not mentioned in any skills today, but his role is very important." / accepted proposal (arch-ai, 12:40 PT): Profile role file, one copy, harness-neutral: .atm-bd/<profile>/roles/<file>, written by atm-bd install. Repo role text for any roster role (including publisher): .atm/roles/<role>.md. Repo role text for one profile, used only while that profile's phase is active: .atm/roles/<profile>/<role>.md. atm-bd instructions reads all three. / Rand 12:40: "Accept"

Said by Rand Lee, arch-ai session 2026-12-12 12:11-12:52 PT (role placement); re-recorded with fuller verbatim quote, 2026-12-12. Status: locked. Version 1.

Summary: role: When a repository provides role text for one profile, atm-bd

Scope: changes how atm-bd installs, stores, resolves or delivers role files or role text (atm-bd install, atm-bd instructions, session start, roles.toml, role_files)

Fixtures:
- pass: For an agent with the publisher role, atm-bd instructions includes .atm/roles/lite/publisher.md during a lite phase and leaves it out when none is in progress. Test test_instructions_scopes_repo_role_by_profile compares command output with the same role and file present, first with the lite phase in progress and then with only an unrelated phase running.
- fail: For a publisher, the delivered atm-bd instructions prints .atm/roles/lite/publisher.md whenever lite is installed. It still prints that repository file when a swarm phase is running and there is no lite phase in progress.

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

Fixtures:
- pass: test_repo_implementation_imports_committed_module creates a fixture repository, commits .atm-bd/demo/override.py with RepoProfile, and puts implementation = "override:RepoProfile" in demo’s repository profile settings. After invoking the profile resolver, it asserts RepoProfile was loaded and the imported module’s file is the committed .atm-bd/demo/override.py.
- fail: atm-bd cannot import a module from .atm-bd/<profile>/ even if that module is committed and named in the repository implementation setting. The resolver accepts only modules from installed packages.

## ANC-095

Anchor: When atm-bd install upgrades a profile in a repository that sets implementation for that profile, it must report the implementation setting as an override.

> yes, add this repo-level implementation setting. (accepting arch-ai 13:44: the repo's .atm-bd/<profile>/<profile>.toml names implementation = "<module>:<Class>"; the module may be a file the repo commits, e.g. under .atm-bd/<profile>/, holding a subclass of the profile; the upgrade reports it as an override (ANC-087); delete the setting and file once the fixed package is published)

Said by Rand Lee, arch-ai session 2026-12-12 13:46 PT (profile implementation), 2026-12-12. Status: locked. Version 1.

Summary: implementation: reported at upgrade

Scope: changes how atm-bd selects the class that implements a profile (plugins.specs/resolve, atm_bd.plugins entry points, repo profile settings)

Fixtures:
- pass: test_install_upgrade_shows_repo_implementation passed. It wrote implementation = "repo:Custom" to the repository profile configuration, upgraded the already installed demo profile with atm-bd install, and verified that stdout listed implementation under Overrides.
- fail: The repository sets implementation for profile demo. When atm-bd install upgrades demo, it selects the configured class but prints only the version upgrade and explicitly omits any mention of the implementation override.

## ANC-143

Anchor: No atm-bd or profile command may read every bead in the beads database; each bd query must be limited to the beads of the phase or bead it is working on.

> you don't fucking query all beads in the database, we learned that months ago (re abd-ho4y: atm-bd 0.25.14 start ran one bd show over all 1,609 beads in the shared Dolt database and timed out)

Said by Rand Lee, arch-ai session 2026-12-12 16:06 PT (abd-ho4y), 2026-12-12. Status: locked. Version 1.

Summary: bd: never query all beads

Scope: changes how atm-bd or a profile reads beads from bd (bd show, bd list, bd query, start, verify, cron, queues, console)

Fixtures:
- pass: test_verify_bd_queries_are_phase_scoped passed. In a shared fixture database with alpha and beta phase beads, the trace captured every bd invocation by verify for alpha. Each bd list passed an alpha phase filter, and a targeted bd show named only the current alpha bead. The assertions confirmed no read retrieved a beta bead.
- fail: On start, atm-bd calls bd list without a phase or bead restriction and retrieves every bead in the shared database. Its Python code then discards the beads from other phases.

## ANC-144

Anchor: A bd query for a phase's beads must select the beads labeled with that phase and exclude beads labeled anchor.

> I can tell you it must filter on phase plus filter out anchors.  well known query that was most likely in the common call that got replaced by direct sc-compose call

Said by Rand Lee, arch-ai session 2026-12-12 16:08 PT (abd-ho4y), 2026-12-12. Status: locked. Version 1.

Summary: bd: phase filter excludes anchors

Scope: changes how atm-bd or a profile reads beads from bd (bd show, bd list, start, verify, cron, queues, console, phase collect)

Fixtures:
- pass: The bd query for a phase's beads returns only beads labeled for the requested phase, excluding any labeled anchor. Test test_phase_query_excludes_anchors feeds a requested-phase task, a requested-phase anchor, an unrelated-phase task, and an unlabelled task and verifies that only the requested-phase task appears.
- fail: The delivered bd query for phase beads filters on the requested phase label but explicitly returns every matching bead even when it also carries the anchor label. The query has no anchor exclusion.

## ANC-145

Anchor: Every 'bd list' call in atm-bd and its profiles must go through one shared function; no other code may invoke 'bd list' directly.

> everything that is doing 'bd list' needs to go through a single call.

Said by Rand Lee, arch-ai session 2026-12-12 16:09 PT (abd-ho4y), 2026-12-12. Status: locked. Version 1.

Summary: bd: single bd list call

Scope: changes how atm-bd or a profile reads beads from bd (bd list callers in atm-bd and profile packages)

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
