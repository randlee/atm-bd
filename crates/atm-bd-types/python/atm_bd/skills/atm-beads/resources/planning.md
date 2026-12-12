# Planning in Beads

The phase is a root bead, with a sprint container for each sprint. Beads hold
the plan. Shape the sprint boundaries using [the guidelines](atm-beads-plan-guidelines.md).
For a Markdown input use [the import guide](importing-md-plan.md).

## Writing the plan

1. Run `bd doctor --json`, then identify the phase root, lead, integration branch,
   sprint boundaries and dependencies from the user's source and repository.
2. Create the phase root, stack ledger and sprint containers directly in Beads.
   Record each sprint's deliverables, acceptance criteria, ownership and metadata
   on its container. Add `blocks` edges for hard prerequisites. Beads are the plan.
   Use `bd create --id <root> --type epic --metadata <root-json> <title>` for
   a new root, with `phase` and `integration_branch` in its metadata. Set the
   phase file's `[plugin].root` to that ID. Create `<root>.stack` as a task with
   metadata containing `trunk`, `stack_number` (null until assigned), and
   `layers` (initially `[]`). Create each sprint container with an explicit ID,
   `--labels phase-<x>,stage:<container-stage>`, a description, acceptance
   criteria, and the sprint metadata described below. For each new stack or
   container, add its parent edge with `bd dep add <child> <root> --type
   parent-child`; do not combine `--id` and `--parent` on `bd create`. For a hard
   dependency, run `bd dep add <dependent-container> <predecessor-container>`.
   Check that each ID is unused before creating it; inspect an existing root
   rather than overwriting it. Preserve the phase file's existing settings.
3. Run `/plan-hardening` on the phase beads before dispatch. Read `.atm-bd/phase-<x>.toml` for `[plugin].profile`; its installed skill's
   `resources/pour.md` documents the profile's pour hook. Follow that reference to
   attach the execution graph and inspect its receipt.
4. Set the phase file's `plan` to `plans/phase-<x>/phase-<x>.jsonl`. Run
   `atm-bd plan-export --phase <x>` to export the console index and DAG from
   live beads. Commit the index, DAG and phase file to the integration branch,
   then run `atm-bd verify --phase <x>` to compare the committed index with
   the live graph. Re-export, commit and verify after each plan change; beads
   remain the source of truth.

## Phase Root

| Var | Content |
| --- | --- |
| `title` | the phase title; the bead title becomes `phase-<x>: <title>` |
| `description` | goal and the sprint table |
| `design` | phase-level architecture decisions, the boundaries in scope, retained gates |
| `acceptance_criteria` | the phase-level gates |
| `plan_scope`, `parent` | `feature` under the Development epic, or `epic` with no parent |
| `integration_branch` | required: `integration_branch_pattern` from the repository configuration with `{phase}` = `<x>`; the phase root records this branch |

## Sprint Container

| Var | Content |
| --- | --- |
| `title` | the sprint title; the bead title becomes `<sprint>: <title>` |
| `description` | goal, deliverables, required work, and what the sprint does not close |
| `design` | public contract, types, code samples, exact targets |
| `acceptance_criteria` | acceptance criteria and the validation commands |
| `parent` | the phase root |

Its labels (`phase-<x>`, `stage:sprint`, `stack:<stack>`, `train:<t>` when
set) and metadata come from these required vars:

| Var | Value |
| --- | --- |
| `sprint` | `d-5` |
| `stack` | `phase-<x>`: the phase is one stack |
| `layer` | planned position, 1 = bottom |
| `branch` | `sprint/<phase>-<n>-<slug>` |
| `pr_target` | planned: branch of its nearest `must_follow` prerequisite, the one it builds on, or the root's `integration_branch` when it has none; never a parallel sibling; a lower bound: the PR's actual base is it or a descendant of it |
| `worktree` | `<worktree_base>/<branch>` |
| `relation` | `root`, `must_follow` or `parallel_safe` |
| `closure_type` | from the guidelines' closure types |
| `target_boundary` | the one boundary the sprint closes |
| `owned_paths` | files and crates the sprint owns: its file fence |
| `requirements` | every REQ id that governs the work (`LOG-001`, `OTLP-008`, `ATM-BASE-3`, `NFR-…`), or exactly `["NONE"]` |
| `adrs` | every ADR that governs the work (`ADR-011`), or exactly `["NONE"]` |
| `difficulty` | `hard`, `normal` or `fast`; the plan names no agent |

Optional: `model_class` (`astra`, `terra`, `luna`), `release_train`,
`priority`.

A sprint too large for one agent's context is split at planning into subtasks
under one coordinating dev, never into independent sibling sprints with no shared
context: one agent holding the whole design produces better code. `stage:subtask`
child beads under the sprint container (`<container>.sub-<n>`), each sized for one
background subagent, with `metadata.model_class` set where it differs from the
sprint's. The split sprint's own dev is a frontier-class agent (its `model_class`
says so) that runs each child with a background subagent, merges every
result into its own worktree, and closes every child before closing its own bead;
the lead never dispatches them.

`requirements` and `adrs` are never left empty. The dev reads each listed id
before coding, QA checks the change against each one, and plan review
rejects a list that is missing, names an id that does not exist or does not
govern the work, or leaves out one the work touches. `NONE` is a claim the
author makes, and plan review checks it like any other.

### New Ids

This is the one exception to "the id must exist", and every other file
links here. A sprint may list a requirement or ADR id that its governing
document does not have yet only when both of these hold:

1. the document is in the sprint's `owned_paths`;
2. a deliverable in the bead's description names the id and says the sprint
   adds it.

Plan review checks both; if either fails, the id
is unknown and blocking. QA
checks that the definition landed in the document at the reviewed commit;
if it did not, that is a blocking finding.

Branch and id naming follows the repository's "Plan Naming" in its QA policy
(`policy_path` in the repository configuration) and the shared rules in the guidelines'
"Naming" section; the doc file names there do not apply.

## Stack and checks

The phase has one append-only stack on its integration branch. Planned branches,
worktrees and prerequisite edges must agree. Sprints that can run concurrently
must have disjoint owned paths; order those that overlap. Validate the plan and
review its graph before invoking the profile's pour hook.
