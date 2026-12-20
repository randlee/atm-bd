# Phase i design

## i-1: delete stale legacy resource copies
- Consumer search first: `git grep -n "skills/atm-beads/resources\|skills/atm-bd-lite/resources"` in code, tests, skills and docs. Retarget any live reference to `.atm-bd/<skill>/resources/...`; history files are exempt. State the search in the PR body.
- `git rm` the 15 files listed in intent.md.
- Acceptance:
  1. `git grep -n "plans/phase-<x>"` finds no instruction outside history.
  2. A fresh `atm-bd install atm-bd-lite` in the PR worktree (after installing sc-gh-stack there with the PLUGIN_UNAVAILABLE remedy) recreates none of the deleted files.
  3. test_graph_export_uses_configured_plan_location passes.
  4. CI is green and the line cap is unchanged.
- Owned: the 15 files plus any retargeted references.
