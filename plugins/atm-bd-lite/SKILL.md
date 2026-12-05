---
name: atm-bd-lite
version: 0.22.0
description: Lightweight ATM Beads profile with task hooks and QA, without a sanity stage.
---

# atm-bd-lite

The lite profile provides the minimal ATM Beads workflow: task assignment, task start, and task close
hooks, followed by QA. It does not add a sanity stage. The profile manifest is `profile.toml`; hook
implementations and their behavior tests are kept under this skill.

Install the profile using an `atm-bd-orchestration` checkout that provides a compatible `atm_bd_core.install` and
`atm_bd_types`, plus this `atm-bd` checkout that provides the profile. Replace `<orchestration>` and `<atm-bd>` with those checkout paths,
`<primary>` with the phase repository, `<phase>` with the phase name, and `<owner/repo>` with its provider repository:

Before installation, set `integration_branch` in `<primary>/.atm-bd/phase-<phase>.toml` to the phase root's integration
branch. Set `dev_agent` and `qa_agent` in `<atm-bd>/plugins/atm-bd-lite/policy.toml` to member identities
in the target team, and set `phase-lead` in the phase file to the phase lead's member identity. The installer copies
the policy into the installed profile.

```sh
uv run --project <orchestration>/plugins/atm-bd-orchestration/core python -m atm_bd_core.install \
  <atm-bd>/plugins/atm-bd-lite/profile.toml <primary> <phase> \
  --checkout <orchestration> --repo <owner/repo>
```

The installer registers all three hooks and the phase cron using generated launchers and verifies the registrations.
It does not create or edit the phase file. The shared cron collector uses `integration_branch` to read the stack
and check its integration target. Agent parameters are intentionally blank in the distributed policy; missing
identities or templates produce configuration actions. QA uses `templates/qa.xml.j2`.
