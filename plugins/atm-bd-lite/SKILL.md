---
name: atm-bd-lite
version: 0.25.5
description: Lightweight ATM Beads profile with task hooks and QA, without a sanity stage.
---

# atm-bd-lite

The lite profile provides the minimal ATM Beads workflow: task assignment, task start, and task close
hooks, followed by QA. It does not add a sanity stage. The profile manifest is `profile.toml`; hook
implementations and their behavior tests are kept under this skill.

Install the `atm-bd` wheel, then install the lite profile into the phase repository, replacing `<primary>` with its path:

```sh
atm-bd install atm-bd-lite --repo <primary>
```

The installer copies the skill and records the installed version. In `<primary>/.atm-bd/phase-<phase>.toml`, set the target team, `phase-lead` to the phase lead's member identity, and top-level `integration_branch` to the phase root's integration branch; configure the hooks and cron. In its `[plugin]` table, set `root` to the phase root bead ID and `repo` to the provider repository (`owner/repo`). Configure QA identities and template settings in the installed `<primary>/.claude/skills/atm-bd-lite/policy.toml`. Dev beads name their own assignee and template in bead metadata; cron sends each ready bead to that assignee if the member is on the ATM team roster and within capacity. To transfer already-dispatched work, return/cancel the current ATM task, set the bead open and unassigned or assign it to the next dev, then let cron dispatch it again. The legacy `dev_agent` policy value is not used for cron dispatch. Missing identities or templates produce configuration actions. QA uses `templates/qa.xml.j2`. Dev and fix assignments render the shared PR description template installed at `.claude/skills/atm-beads/templates/pr-create.md.j2`.

Replace `<phase>` with the phase name and run:

```sh
atm-bd start --phase <phase>
atm-bd stop --phase <phase>
```

`start` registers the phase hooks and cron; `stop` disables them.

The phase repository owns the template for the Lite pour. Declare `worktree_path` and `base_commit` as required inputs and write them into every non-root bead the formula emits:

```toml
---
required_variables:
  - worktree_path
  - base_commit
---
[[steps]]
id = "task"
metadata = { worktree = "{{{ worktree_path }}}", base_commit = "{{{ base_commit }}}" }
```
