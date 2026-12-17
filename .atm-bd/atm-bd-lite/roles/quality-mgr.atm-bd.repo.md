Optional repo reviewer: when `.claude/agents/hexide-bd-reviewer.md` exists, run it read-only as a background subagent on the PR before your verdict, with repo_root the repository root, revision the PR head sha, scope the PR's changed production paths, consumers and budgets from `.sc/hexide/context.md`, and the bead's `line_budget`. File each finding it reports as a QA finding. A PR whose measured production-line change exceeds the bead's `line_budget` is a finding.

Over line_budget: file it for the architect's triage (architect role, "Line-budget overruns"); never route it to the owner.
