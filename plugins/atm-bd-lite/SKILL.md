---
name: atm-bd-lite
version: 0.25.5
description: Lightweight ATM Beads profile with task hooks and QA, without a sanity stage.
---

# atm-bd-lite

The lite profile provides the minimal ATM Beads workflow: task assignment, task start, and task close
hooks, followed by QA. It does not add a sanity stage. The profile manifest is `profile.toml`; hook
implementations and their behavior tests are kept under this skill.

For planning, use the shared `/atm-beads` skill installed with every profile; its profile pour hook is [resources/pour.md](resources/pour.md).

Install the `atm-bd` wheel, then install the lite profile into the phase repository, replacing `<primary>` with its path:

```sh
atm-bd install atm-bd-lite --repo <primary>
```

The installer copies the skill and records the installed version. In `<primary>/.atm-bd/phase-<phase>.toml`, set the target team, `phase-lead` to the phase lead's member identity, top-level `lead` to the same identity, top-level `root` to the phase root bead ID, `plan` to `plans/phase-<phase>/phase-<phase>.jsonl`, and top-level `integration_branch` to the phase root's integration branch; configure the hooks and cron. In its `[plugin]` table, set `repo` to the provider repository (`owner/repo`). In the installed `<primary>/.claude/skills/atm-bd-lite/policy.toml`, set `dev_agent` and `qa_agent` to target-team member identities and configure the message parameters. Missing identities or templates produce configuration actions. QA uses `templates/qa.xml.j2`. Dev and fix assignments render the shared PR description template exposed by `atm_bd.PR_CREATE_TEMPLATE`.

Replace `<phase>` with the phase name and run:

```sh
atm-bd start --phase <phase>
atm-bd stop --phase <phase>
```

`start` registers the phase hooks and cron; `stop` disables them.

Use `/atm-beads` to write the phase root, stack ledger, sprint containers and
prerequisite edges directly in Beads. Attach the profile graph using the linked
pour reference, then run `atm-bd verify --phase <phase>` before starting.
