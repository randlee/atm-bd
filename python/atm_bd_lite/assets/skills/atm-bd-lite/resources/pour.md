# Profile pour hook

Commit `.atm-bd/phase-<phase>.toml` when pouring the phase. Run `atm-bd plan-export --phase <phase>` and commit the configured index, its adjacent `.beads.jsonl` export, and DAG page.

After the shared `/atm-beads` plan has been reviewed and its phase root, stack
ledger and sprint containers exist, the phase lead attaches this profile's
execution graph. Run all commands from the phase repository. The installed
formula source is `.atm-bd/atm-bd-lite/formulas/`; do not use the Beads
formula registry as a source. Keep request and receipt files under
`.atm-bd/pour/` and inspect preview output before writing.

For each sprint, make a `sc-compose/beads/v1` JSON request with `operation`
`preview_attach`, absolute `working_directory` set to the repository root,
`template` set to `.atm-bd/atm-bd-lite/formulas/sprint-group.formula.toml.j2`,
`rendered_formula` set to a unique absolute `.atm-bd/pour/<sprint>.formula.toml`, and
`formula_name` set to `sprint-group`. Set both `parent` and
`compose_variables.parent` to the sprint container ID, and both `ref` and
`compose_variables.ref` to `group`. Set `bead_variables` to `{}` and
`relations` to `[]`.

Populate `compose_variables` from the reviewed plan and installed configuration:

- `phase`, `sprint`, `stack`, `layer`, `difficulty`, `branch`, `worktree`,
  `pr_target`, `priority` and `line_budget` come from the sprint container and
  its plan, or from the triage request.
- `stack_bead` is the phase root's stack ledger ID; `checked_title` is the
  sprint title and `phase_feature` the phase root title.
- The team comes from `.atm-bd/phase-<phase>.toml`. `architect` is
  `[plugin].architect` in that file; when not set, the team's roster member
  with role `architect` (`atm members --team <team> --json`); when there is
  none, the phase `lead`. `dev` and `qa` are
  member identities in the team's roster. Use a named developer from the
  sprint source when present, otherwise choose a dev member; the profile's
  policy `dev_agent` and `qa_agent` provide defaults when configured.
- Set `policy_path` to the installed `.atm-bd/atm-bd-lite/policy.toml`.
  Take `lint_command` from the repository's documented lint or validation
  command in its README, CONTRIBUTING guide, or CI workflow; use the command
  that repository actually runs. If the repository has no lint command, set
  `lint_command` to the empty string (`""`), note that no lint command is
  configured, and continue without asking the lead to supply one. Do not invent
  a command. `reviewers_round1` is the JSON list of QA reviewers for the sprint,
  from the reviewed plan or the configured QA member.

Use `atm members --team <team> --json` to verify recipients. If a necessary
value cannot be found or derived, report the missing field; do not invent a
repository or identity. The planned worktree and branch are names, not existing
worktrees or branches; execution creates them under the profile's task flow.

Before **each** preview and attachment, set `REQUEST` to the request file and
run this check from the phase repository. It stops if the request names an
unknown or renamed parent, or if the two parent fields disagree:

```bash
set -euo pipefail
PARENT=$(jq -er '.parent | select(type == "string" and length > 0)' "$REQUEST") || { echo "POUR_PARENT_INVALID: update both request parent fields to the live bead id and retry." >&2; exit 1; }
COMPOSE_PARENT=$(jq -er '.compose_variables.parent | select(type == "string" and length > 0)' "$REQUEST") || { echo "POUR_PARENT_INVALID: update both request parent fields to the live bead id and retry." >&2; exit 1; }
if [ "$PARENT" != "$COMPOSE_PARENT" ] || ! bd show "$PARENT" --json | jq -e --arg id "$PARENT" 'any(.[]; .id == $id)' >/dev/null; then
  printf 'POUR_PARENT_INVALID: parent %s is missing or differs from compose_variables.parent. Update both request parent fields to the live bead id, then retry.\n' "$PARENT" >&2
  exit 1
fi
```

Run `sc-compose bead preview-attach --request <request.json> --json`. After
review, change the request operation to `attach`, rerun the parent check, set `pour_authorization` to
`CreatePersistentBeads`, and run `sc-compose bead attach --request <request.json>
--json`. Each attachment creates `<parent>.group-dev`, `<parent>.group-qa`, and
`<parent>.group-triage`. For each hard predecessor, add a `blocks` dependency
from the dependent dev bead to the predecessor sprint container, then inspect
`bd show` and `bd ready`. These steps are a substitute for the shared planner's
profile hook; there is no extra execution stage.

Attach the phase-end formula once under the phase root using the same request
shape, the template `.atm-bd/atm-bd-lite/formulas/phase-end.formula.toml.j2`,
`formula_name` `lite-phase-end`, and a stable `ref` such as `end`. Its compose
variables are `phase`, `lead`, `architect`, `qa`, `worktree`, `base_commit`, `parent`, and
`ref`; take the base commit from the reviewed integration branch. Set optional
`base_branch` and `integration_branch` when they differ from `develop` and
`integrate/phase-<phase>`, respectively. Preview and
attach as above, and wire its first step after all sprint containers. Verify the
phase graph before running `atm-bd start --phase <phase>`.
