# Plan gate

After plan hardening and before dispatching work, create a plan-review bead under
its phase root. For a new phase use `<root>-plan-qa`; for an addition to an
already reviewed phase use the next unused `<root>-plan-qa-<n>` and gate only
the new containers. Add a blocks dependency from each affected container to the
review bead. Use `bd dep add <review-bead> <root> --type parent-child` for the
parent edge; `bd create --id` and `--parent` cannot be combined.

```sh
bd create --id <review-bead> --type task -l phase-<phase>,stage:plan-review --title "phase-<phase>: plan review"
bd dep add <review-bead> <root> --type parent-child
bd dep add <container> <review-bead>  # repeat for each gated container
```

Export the index and DAG with `atm-bd plan-export --phase <phase>`, commit the
phase file and both outputs to the integration branch, and run `atm-bd verify
--phase <phase>`. Resolve every blocking issue before dispatch. Check that no
`stage:plan-finding` bead remains open and that plan-hardening step 6 returned
valid fenced JSON. Select the QA member from the phase team's roster and assign
the review bead with the installed template:

```sh
atm task assign <qa-member>@<team> --task-id <review-bead> \
  --template .claude/skills/atm-bd-lite/templates/plan-review-template.xml.j2 \
  --vars <scratch>/plan-review-vars.json
```

The vars file provides `task_id`, `root`, `phase`, `round` (starting at 1),
`integration_branch`, `worktree_path`, `plans_dir`, `requirements_globs` and
`adr_globs`. Set `carry_forward` to the open finding lines for a recheck.
Keep this file outside the repository. The QA assignment closes the bead only
on a clean PASS; findings and refusals leave it open. Fix any findings in Beads,
then assign a new review round with the carried lines. The gate allows at most
three rounds. Do not dispatch the gated containers until the bead is closed.
