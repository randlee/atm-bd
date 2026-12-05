---
name: atm-bd-lite
version: 0.23.0
description: Lightweight ATM Beads profile with task hooks and QA, without a sanity stage.
---

# atm-bd-lite

The lite profile provides the minimal ATM Beads workflow: task assignment, task start, and task close
hooks, followed by QA. It does not add a sanity stage. The profile manifest is `profile.toml`; hook
implementations and their behavior tests are kept under this skill.

Install the lite profile into the target repository with the `atm-bd` wheel installed. Replace `<primary>` with the phase repository, `<phase>` with the phase name, and `<owner/repo>` with its provider repository:

Before installation, set `integration_branch` in `<primary>/.atm-bd/phase-<phase>.toml` to the phase root's integration
branch. Set `dev_agent` and `qa_agent` in `<atm-bd>/plugins/atm-bd-lite/policy.toml` to member identities
in the target team, and set `phase-lead` in the phase file to the phase lead's member identity. The installer copies
the policy into the installed profile.

```sh
atm-bd install atm-bd-lite --repo <primary>
```

Install the local `bd-cache-rs` 0.2.0 wheel built from beads-cache into the same Python environment.
The installer copies the skill and records the installed version. Configure `.atm-bd/phase-<phase>.toml`
with the target team, `phase-lead`, hooks and cron, then run:

```sh
atm-bd start --phase <phase>
atm-bd stop --phase <phase>
```

`start` registers the phase hooks and cron; `stop` disables them. Set `integration_branch` in the phase
file to the phase root's integration branch. Configure the installed `policy.toml` with the target team's
agent identities and message parameters; missing identities or templates produce configuration actions.
QA uses `templates/qa.xml.j2`.
