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

Anchor: The close hook of an atm-bd profile must not exceed 100 lines.

> start w/ 100 for cron, 100 for close hook.

Said by Rand, rev3 A1b; Rand 18:22 "yes", via arch-ai, 2026-11-30. Status: locked. Version 1.

Summary: A1b

Scope: the atm-bd repository, the task-close hook of atm-bd-lite

Deterministic check to pair with the development gate: Count lines in the atm-bd-lite task-close hook source file once its migration path is established; the count must be <= 100. Path: TBD by migration.

## ANC-006

Anchor: The subcommand `atm-bd verify --phase <x>` must allow a profile plug-in to run its own validation code.

> I think validation needs to move to a 'atm-bd verify --phase <x>' subcommand.  This would allow a 'plug-in' to call custom validation code.

Said by Rand, rev3 A10b; Rand 18:22 "yes", via arch-ai, 2026-11-30. Status: locked. Version 1.

Summary: A10b

Scope: the atm-bd repository, the `verify` subcommand of the atm-bd tool and the validation code of the profiles atm-bd-lite, hexide-lite and hexide-swarm
