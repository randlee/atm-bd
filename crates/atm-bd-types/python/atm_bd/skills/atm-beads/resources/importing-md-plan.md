# Importing a Markdown Plan

Translate an existing Markdown phase or sprint plan into beads. Preserve the
source as history; the beads become authoritative. Map the text to the fields
below, retaining its work, acceptance criteria, dependencies and validation.

## Procedure

Read the entire source and repository configuration. Create the phase root, stack
ledger and sprint containers directly in Beads, carrying across the source's
work, acceptance criteria and dependencies. Follow [planning](planning.md) and
verify the resulting live graph. Leave the Markdown as historical context.

## Mapping

### Phase root (whole-phase import only)

| Bead var | Markdown source |
| --- | --- |
| `phase` | frontmatter `phase`, lower-cased (`D` → `d`) |
| `id` | `<prefix>-phase-<x>` (`{{ bead_prefix }}-phase-d`) |
| `plan_scope` | `feature` for a phase under the Development epic |
| `parent` | the Development epic (`{{ bead_prefix }}-<epic>`) |
| `title` | H1 without the `Phase <X> — ` prefix |
| `description` | the intro paragraphs and the sprint table |
| `design` | the stream / branch table and "Scope and retained gates" |
| `acceptance_criteria` | the phase-level gates (retained gates, release gates) |
| `integration_branch` | `integration_branch_pattern` from the repository configuration with `{phase}` = `<x>` |

### Each sprint

| Bead var | Markdown source |
| --- | --- |
| `sprint` | frontmatter `id`, lower-cased with `.` → `-` (`D.4` → `d-4`) |
| `id` | `<prefix>-<sprint>` (`{{ bead_prefix }}-d-4`); execution beads are created by the active profile |
| `parent` | the phase root's id |
| `title` | H1 without the `<id> — ` prefix |
| `model_class` | frontmatter `model_class` (or the model of the sprint table's `agent:model`) |
| `relation` | frontmatter `relation` (`root`, `must_follow`, `parallel_safe`) |
| `difficulty` | frontmatter `difficulty` (`hard`, `normal`, `fast`) |
| dependency | each `must_follow` parent's sprint (`d-5`); the active profile wires the predecessor dependency |
| `closure_type`, `target_boundary` | frontmatter or the "Closure" section |
| `owned_paths` | the "Owned Paths" section, else "Exact Targets", plus `owned_docs` (see Checks) |
| `description` | Goal, Deliverables, Required Work, and Non-closure, in that order, as markdown |
| `design` | Explicit Code Samples ("Public contract"), Exact Targets, and the dependency rationale |
| `acceptance_criteria` | Acceptance Criteria and Required Validation (the commands) |

| `requirements` | frontmatter `requirements`, plus every REQ id the body relies on (`LOG-001`, `OTLP-008`, `NFR-…`). Exactly `["NONE"]` only when the author says no requirement governs the sprint |
| `adrs` | frontmatter `adrs`, plus every ADR the body relies on (`ADR-011`). Exactly `["NONE"]` only when the author says so |
| `release_train` | frontmatter, when present |
| `branch` | `sprint/<sprint>-<slug>`, with the slug taken from the doc's branch or file name |
| `worktree` | `<worktree_base>/<branch>` |
| `stack` | `phase-<x>`: the phase is one append-only stack |
| `layer`, `pr_target` | `pr_target` is the branch of the sprint's nearest `must_follow` prerequisite, the one it builds on, or the phase root's `integration_branch` when it has none; never a parallel sibling. Number the layers in the sprint table's order among sprints of the same dependency depth, and by sprint number within a row. `layer` is the plan's intent: layers really stack in completion order, and lead records the actual `layer` at link time |
| execution graph | the active profile pours its own stages under the sprint |

Section headings vary between plans. Map a section by what it holds, not by
its exact title: "Goal and dependency" is the Goal plus the dependency
rationale; "Non-closure" and "This Sprint Does Not Close" are the same
section; "Public contract" is the code samples.

Markdown-only mechanics are dropped rather than carried over:

- merge-forward triggers;
- "PR-completion trigger";
- the per-sprint `base`;
- frontmatter `assignee` (the plan names no agent);
- `status`.

The dependency edges replace them.

## Checks

Run every check before rendering except the id-exists row, which is step 6.
**Blocking** stops the import. **Warn** is reported with the import but
does not stop it.

| Check | Level | What to do |
| --- | --- | --- |
| Any bead id already exists (step 6) | blocking | stop; update the existing bead instead |
| One-plan import: the phase root does not exist, or is not a `feature` or `epic` | blocking | import the phase first |
| A sprint's `status` is not `planned` (in progress, complete) | blocking | ask the author: finish it on the old workflow, or import it as closed |
| `closure_type` or `target_boundary` missing | blocking | ask the author; do not infer them from the goal |
| No owned code paths: no "Owned Paths" and no "Exact Targets" (`owned_docs` alone is not enough) | blocking | ask the author for the file fence |
| Owned paths taken only from the Deliverables list (no "Owned Paths" or "Exact Targets" section) | warn | import them and list them for the author to confirm |
| Two sprints that can run at once (`parallel_safe`, or neither depends on the other) with overlapping owned paths or `owned_docs` | blocking | the author makes one `must_follow` or splits the sprint |
| No requirement ids and no explicit "no requirements" statement, or the same for ADRs | blocking | ask the author for the ids, or for an explicit `NONE` |
| A REQ or ADR id is not in a governing document (`requirements_globs` / `adr_globs` in the repository configuration), and does not meet [New Ids](planning.md#new-ids) | blocking | ask the author |
| An id with the REQ shape (`LOG-001`) used for something else, such as an error code | warn | list it; do not put it in `requirements` |
| The phase's `integration_branch` does not exist on origin | warn | lead creates it before the first dispatch |
| Acceptance criteria or validation commands missing | blocking | ask the author |
| No design content (no code samples, no exact targets) | blocking | ask the author; "no contract change" must be stated by the author with a reason |
| `depends_on` names a sprint that is not in the plan or in beads | blocking | ask the author |
| `must_follow` without a parent, or a dependency cycle | blocking | ask the author |
| Sprint table, branch table and sprint docs disagree (missing doc, extra doc, different relation) | blocking | ask the author which is right |
| The planned branch or worktree already exists (`git ls-remote`, `git worktree list`) | blocking | ask the author: rename it, or finish that sprint on the old workflow |
| Branch name is not `sprint/<p>-<n>-<slug>`, and no branch exists yet | warn | rename it at import and list the old and new names |
| `difficulty` missing or not `hard`, `normal` or `fast` | blocking | ask the author |
| Frontmatter `base` is not the phase root's `integration_branch` | warn | ignore it; the stack's layer 1 targets the `integration_branch` |
| Requirement or ADR ids named in the body but not in frontmatter | warn | add them to `requirements` / `adrs` and list them |

The report to the plan's author is one line per gap: `<doc>: <field>: <what is missing or
conflicting>`. It lists the blocking gaps first, then the warnings.
