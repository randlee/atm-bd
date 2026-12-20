# Phase h (hotfix): a refused bead never stalls silently

Request (issue #544, Rand 2026-12-19 "serious"): "a refused task never leaves the phase stalled without someone being told. Every refusal ends in either a re-dispatch or a message to the phase lead naming the bead and the fix, on the next tick."

Base: develop 1122e0b2 (0.25.56).

## Findings that set the scope
- Dev refusals already re-dispatch on develop. dev.xml.j2:25 follows REQ-ABL-0037 (`bd update <task> --status open` only), so the assignee stays and cron's assign_actions re-sends the bead on the next tick (REQ-ABL-0039). g-2's stall today came from a stale installed copy (the old refuse() clearing the assignee). Reinstalling at 0.25.56 fixed it.
- One template still clears the assignee on refusal: plugins/atm-bd-lite/templates/land-assignment.xml.j2:19 (`--status open --assignee ""`, "verify ... open and unassigned"). A refused land or complete_pr bead is therefore skipped by cron with no message.
- Not in scope:
  - triage-assignment.xml.j2:28 releases the fixes parent so auto-close (REQ-ABD-0060) can close it. That's not a refusal.
  - SKILL.md:21 and roles/lead.md:9 describe transfer of work, which correctly unassigns.

## Out of scope (owner approval needed; separate)
A lead message for a ready bead with no assignee would be a cron addition. It's raised with Rand and not part of this hotfix.
