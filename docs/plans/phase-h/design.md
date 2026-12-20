# Phase h design

## h-1: land and complete_pr refusals keep the assignee (REQ-ABL-0037, REQ-ABL-0039)
- plugins/atm-bd-lite/templates/land-assignment.xml.j2:19, step `return`: replace `bd update <task> --if-assignee "$ATM_IDENTITY" --status open --assignee "" --actor "$ATM_IDENTITY"` with `bd update <task> --if-assignee "$ATM_IDENTITY" --status open --actor "$ATM_IDENTITY"`, and "verify ... that the bead is open and unassigned" with "verify ... that the bead is open and still assigned to you". Change nothing else in the step. This matches dev.xml.j2:25.
- Test, in plugins/atm-bd-lite/tests, marked `@pytest.mark.records("REQ-ABL-0037", "REQ-ABL-0039")`:
  - (1) the rendered land-assignment `return` step contains `--status open` and no `--assignee ""` on the task bead;
  - (2) cron_collect.assign_actions, given rows with an open, unblocked land bead that still has its assignee and no open task, returns one task.assign for that assignee (controlled input, no timing).
- Run the installer in the PR worktree, so the installed copy under `.atm-bd/atm-bd-lite/templates/` matches.
- Cap: line_budget unchanged (template and test only).
- Owned: plugins/atm-bd-lite/templates/land-assignment.xml.j2, the new test file, and the installed copies of that template.
