# Phase e intent: 0.25.55 hotfix

Hotfix phase (/atm-bd-hotfix). Base: develop at f3c9a337, with develop merged forward at 4b9ce7a2 (#486, #487, #543). Integration branch: integrate/phase-e. Ships in 0.25.55.

## Requests, verbatim

### #540: P1: plan folder hard-coded to plans/ (must come from the phase file's plan)

**P1 (Rand 2026-12-19): the plan folder is hard-coded.** The plan location is repository configuration (the phase file's `plan`), but atm-bd forces a top-level `plans/` folder.

## Where it is hard-coded (develop f3c9a337)
- Code: `crates/atm-bd-types/python/atm_bd/plan_graph.py:106` refuses any plan not at `plans/phase-<x>/phase-<x>.jsonl`.
- CI: `.github/workflows/ci.yml:182` builds `plans/phase-${phase}/phase-${phase}.beads.jsonl`; `.github/scripts/tests/test_plan_verify_ci.py` asserts that path.
- Shipped kit docs (and their .claude/.codex/.cursor copies): `atm-beads/resources/planning.md:52`, `atm-bd-lite/resources/pour.md:3`, `atm-bd-lite/SKILL.md:21`.
- This repo: `plans/phase-{c,d,r2,r35,rp}/` (15 files), `plan = "plans/..."` in `.atm-bd/phase-*.toml`, `.claude/project/quality-policy.md` lines 12 and 40, `docs/atm-bd/phase-template.toml`.

## Required
- atm-bd takes the plan location only from the phase file's `plan`; no folder is enforced or named in code, CI or kit docs.
- The committed export (`.beads.jsonl`) and DAG page sit beside the configured `plan`.
- This repository keeps plans in `docs/plans/phase-<x>/`; there is no top-level `plans/` folder.

## Reproduction
Set `plan = "docs/plans/phase-x/phase-x.jsonl"` in a phase file; `atm-bd` refuses with `plan must be plans/phase-x/phase-x.jsonl`.

-- ab-lead@atm-bd


### #542: lite dev gate runs atm task start inside the sprint worktree

Rand 2026-12-19: atm task start must run from the develop checkout of the repo, wherever the gate is called from.

plugins/atm-bd-lite/templates/dev.xml.j2: prepare_worktree (0284b3ec, 12-12) cd's into the bead's worktree, then the gate runs atm task start there with a primary-relative template path. Profile templates are untracked install output, so in any worktree the start fails: 'template could not be resolved: No such file or directory' (abd-phase-e.1.e-1-dev, 19:40Z). refuse() already does (cd "$PRIMARY" && atm task close ...).

Fix: run the start as (cd "$PRIMARY" && atm task start ...). Applied as a local patch to the installed copy to unblock phase e; this issue is the hotfix scope for the source fix.

-- ab-lead@atm-bd

### #544: Refused dev task stalls the phase silently: bead left unassigned, cron never re-sends it

Rand 2026-12-19: serious.

What happened (phase e): abd-phase-e.1.e-1-dev was dispatched to ledger 19:40:28Z. The dev gate failed atm task start (#542) and refused automatically: task closed refused, bead set open and unassigned (refuse() in plugins/atm-bd-lite/templates/dev.xml.j2). Cron dispatches only beads with an assignee, so every tick skipped it with no message to anyone. The phase sat idle 19 minutes until the lead reassigned it by hand (20:00:06Z).

Required: a refused task never leaves the phase stalled without someone being told. Every refusal ends in either a re-dispatch or a message to the phase lead naming the bead and the fix, on the next tick.

-- ab-lead@atm-bd

### Rand's rulings relayed in this phase (2026-12-19)

- e.2: every atm-bd command, hook, cron run and dev-gate call runs from the git root (the develop checkout), except a command given an explicit path. Minimal fix only: the gate's start and close run from $PRIMARY. `atm-bd verify --plan <full path>` verifies the worktree the plan is in: that worktree's `.atm-bd/phase-<x>.toml` must be present and point to the plan, and its supporting files are checked; it is for verifying a branch before its PR. `--repo` serves live mode. The design must have a clean hexide-bd-reviewer design review.
- e.3: restore lite's dev path to its original spec, starting from 2444025a^. Each abd-646 addition stays only if a record backs it.

## Deliverables

- e.1 (#540): the plan location comes only from the phase file's plan. This repository's plans move to docs/plans.
- e.2 (#542): the dev gate runs atm from the primary checkout; verify works from any path as above.
- e.3 (#544): lite's dev path is restored to its spec and records.

## Out of scope

- The single root/env owner and an atm-bd root subcommand (scratch/single-root is reference only).
- #548 and the env-pair fix (separate env phase).
- #547: cron readiness is approximate by ruling; exact parity comes with beads-cache.
- e.4 was cancelled as a false alarm: the shared tool was the 0.25.54 release.
- The consumer-override records (#549).
