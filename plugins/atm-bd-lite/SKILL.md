---
name: atm-bd-lite
version: 0.25.37
description: Lightweight ATM Beads profile with task hooks and QA, without a sanity stage.
---

# atm-bd-lite

The lite profile provides the minimal ATM Beads workflow: task assignment, task start, and task close
hooks, followed by QA. It does not add a sanity stage. The profile manifest is `profile.toml`; hook
implementations and their behavior tests are kept under this skill.

For planning, use the shared `/atm-beads` skill installed with every profile; its profile pour hook is `.atm-bd/atm-bd-lite/resources/pour.md`.

Install the `atm-bd` wheel, then install the lite profile into the phase repository, replacing `<primary>` with its path:

```sh
atm-bd install atm-bd-lite --repo <primary>
```

The installer copies the skill and records the installed version. In `<primary>/.atm-bd/phase-<phase>.toml`, set the target team, `phase-lead` to the phase lead's member identity, top-level `lead` to the same identity, top-level `root` to the phase root bead ID, `plan` to `plans/phase-<phase>/phase-<phase>.jsonl`, and top-level `integration_branch` to the phase root's integration branch; configure the hooks and cron. In its `[plugin]` table, set `repo` to the provider repository (`owner/repo`). Configure QA identities and template settings in the installed `<primary>/.atm-bd/atm-bd-lite/policy.toml`. Dev beads name their own assignee and template in bead metadata; cron sends each ready bead to that assignee if the member is on the ATM team roster and within capacity. To transfer already-dispatched work, first reopen and unassign the bead, verify it is open and unassigned, then close the current ATM task as `cancelled` or `refused`. After the task closes, assign the bead to the next dev and let cron dispatch it again. The legacy `dev_agent` policy value is not used for cron dispatch. Missing identities or templates produce configuration actions. QA uses `.atm-bd/atm-bd-lite/templates/qa.xml.j2`. Dev and fix assignments render the shared PR description template installed at `.atm-bd/atm-beads/templates/pr-create.md.j2`.

Replace `<phase>` with the phase name and run:

```sh
atm-bd start --phase <phase>
atm-bd stop --phase <phase>
```

`start` registers the phase hooks and cron; `stop` disables them.

Use `/atm-beads` to write the phase root, stack ledger, sprint containers and
prerequisite edges directly in Beads. Attach the profile graph using the linked
pour reference, then run `atm-bd verify --phase <phase>` before starting.

<!-- ATM timeout code: https://github.com/randlee/atm-core/issues/2724 -->
If close fails with HOOK.TIMEOUT, retry the plain close once. If it times out again, close with all seven fields: certify_bead (the task ID), certify_bd_state=closed, certify_commit (40-hex), certify_pr (integer), certify_reason, certify_at and certify_acknowledgement. The acknowledgement must be I certify <bead> is complete at <commit>, using the same bead and commit.
