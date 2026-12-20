# atm-bd-lite graph (Rand, 9 Dec 2026). The profile must compile to exactly this.

atm-bd-lite is atm-bd-orchestration without the sanity agent. Formulas are orchestration's without sanity
(`sprint-group`, `finding-group`, from atm-bd-orchestration 3e933924a); prompts/task prose come from
atm-bd-orchestration's lite skill (3916f29b4).

1. The lead uses `/atm-beads` to write a DAG of sprints directly in Beads, then verifies it with `atm-bd verify --phase <phase>` and pours the profile graph. Each sprint is a parent bead whose children are a dev bead
   and a QA bead (QA needs dev). The extra layer lets the dev close the dev bead while the sprint cannot close
   until its blocking findings close.
2. QA files findings. A blocking finding has an edge blocking the sprint; important/minor findings have no edge.
3. The architect triages every finding into a fix, grouping them (15 findings are not 15 fixes). A fix is type `fix`
   with the same shape and children as a sprint (`finding-group`: fix + QA). The fix's edge replaces the
   finding's edge; a fix for a non-blocking finding blocks nothing.
4. All work lands on a single /sc-gh-stack.
5. The lead lands the stack, opens a phase PR, and QA runs phase review and findings audit in parallel.
   The architect triages findings into fix groups under the fixes bead; after their QA and all children close,
   the lead completes the phase PR.

Mechanics:
- Cron is a dispatcher: each ready bead goes to the agent named in the bead, with the bead's template
  (`atm task assign --template`). The dispatcher uses bead metadata and roster capacity.
- Every task closes with `atm task close --template <close> --vars <json>`. Every template outlines the work,
  defines DONE, and requires that close.
- task.close validates dev/fix evidence; QA additionally checks that a blocking finding blocks the sprint.
