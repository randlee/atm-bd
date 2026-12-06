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

## ANC-005

Anchor: The close hook of an atm-bd profile must contain at most 150 lines.

> start w/ 100 for cron, 100 for close hook.

Said by Rand, rev3 A1b; Rand 18:22 "yes", via arch-ai, 2026-11-30. Status: locked. Version 2.

Amendment (2026-12-01, Rand, 1 Dec 16:22 PT): close hook limit changed from 100 to at most 150 lines; cron limit unchanged.

> 150 is fine

Summary: A1b

Scope: the atm-bd repository, the task-close hook of atm-bd-lite

Deterministic check to pair with the development gate: Count lines in the atm-bd-lite task-close hook source file once its migration path is established; the count must be <= 150. Path: TBD by migration.

## ANC-006

Anchor: The subcommand `atm-bd verify --phase <x>` must allow a profile plug-in to run its own validation code.

> I think validation needs to move to a 'atm-bd verify --phase <x>' subcommand.  This would allow a 'plug-in' to call custom validation code.

Said by Rand, rev3 A10b; Rand 18:22 "yes", via arch-ai, 2026-11-30. Status: locked. Version 1.

Summary: A10b

Scope: the atm-bd repository, the `verify` subcommand of the atm-bd tool and the validation code of the profiles atm-bd-lite, hexide-lite and hexide-swarm

## ANC-007

Anchor: Code must not be moved into the atm-bd repository before the REQ and ADR records for that code are in place in the atm-bd repository.

> I don't want it 'moved' w/out getting records in place first.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Retired by Rand Lee, 2026-12-05 16:00 PT: atm-bd-lite has no cron. Version 1.

Summary: A0

Scope: the atm-bd repository, every pull request that adds code under the atm-bd tool or the atm-bd-lite profile

## ANC-008

Anchor: The cron of an atm-bd profile must not exceed 100 lines.

> start w/ 100 for cron, 100 for close hook.

Said by Rand, owner-approved 2026-11-30 21:00 PT; rubric pending randlee/plan-anchor#177, 2026-11-30. Status: locked. Version 1.

Summary: A1a

Scope: the atm-bd repository, the former cron script of atm-bd-lite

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
