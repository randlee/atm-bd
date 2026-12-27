# Requirement: atm-bd queues output and options

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0090: atm-bd queues output and options

**Status:** Approved  

### Requirement Statement

`atm-bd queues` reports the beads of one phase by queue. The queue list is, in order (queue, label, next actor): `in_flight` (In flight (ATM task open), assignee); `task_bead_closed` (ATM task open, bead closed, assignee (close task)); `task_stalled` (Active task, assignee stopped (reminders unanswered), lead -> re-engage assignee); `claimed_no_task` (Claimed (in_progress), no ATM task, lead (verify)); `needs_plan_review` (Plan review ready -> needs dispatch, lead -> quality-mgr); `needs_dev` (Dev ready -> needs dispatch, lead -> dev); `needs_qa` (Dev complete -> needs QA dispatch, lead -> quality-mgr); `needs_fix` (QA FAIL -> fix ready, needs dispatch, lead -> dev); `needs_finding_fix` (Finding -> needs fix dispatch, lead -> dev); `minor_backlog` (Minor finding (backlog), lead (schedule)); `container_closable` (All children closed -> close it, lead); `ready_other` (Other ready, no task, lead); `stack_incoherent` (Stack needs the stack writer, lead (stack writer)); `not_ready` (Not ready (prerequisite open), -). The queue table is, in order: the header line `Bead queues · descendants of <root> · <time>`, the line `stack: <stack result>`, one count row per queue of the queue list with its label, count and next actor, then one section of rows for each non-empty queue. The queue list is the baseline list without `needs_sanity` and `needs_dev_fix`, because atm-bd-lite has no sanity stage (ADR-ABD-0011).

This record supersedes the REQ-ABD-0039 statement and acceptance criteria about the JSON keys `ready`, `assigned`, `in_flight`, `blocked` and `next_actions`, and the REQ-ABD-0041 statements about the JSON keys `must_fix`, `report`, `running`, `warnings` and `idle_agents`.

**MUST statements:**

- Without `--json`, `atm-bd queues` MUST print the queue table to stdout, with the `not_ready` queue shown only as a one-line count by kind unless `--all` is given.
- `atm-bd queues` MUST exit with a usage error unless exactly one of `--phase` and `--root` is given.
- With `--stack`, `atm-bd queues` MUST run the github collector on the stack layers the git collector found (REQ-ABD-0100) if and only if the repository's `origin` remote is a github.com URL.
- With `--json`, `atm-bd queues` MUST print, only when there are new rows, one JSON object listing the new rows with `label` and `next_actor` added, where a new row is outside `in_flight` and `not_ready`, at least `--min-age` minutes old (default 10), and not in the `--state-file` file.

### Rationale

Rand Lee, 17 Dec 2026: "look at atm-bd-orchestration version of this method that was expected to be baseline. copy to develop"; "I did not authorize ANY changes other than schema that is not relavent to atm-bd-lite"; "remove the sanity info". The baseline output and options are therefore kept as they are, and only the sanity queues are removed. Owner, phase m requirements rule 12: `gh stack` does not work for repositories not hosted on GitHub, so the github collector runs only in GitHub mode and stack layers come from git. The `--json` mode reports each row once, so a cron tick announces only rows newly dropped into a queue, and the `--state-file` file holds the rows already reported.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run `atm-bd queues --phase <phase>` on a phase fixture and observe on stdout the line `Bead queues · descendants of <root> · <time>`, then `stack: not checked (--stack reads it)`, then the `queue count next actor` heading and 14 count rows in the queue-list order, then one `== <label> (<n>)` section per non-empty queue other than `not_ready`, then `bd not-ready: <counts by kind>` when `not_ready` has rows.
- [ ] Run the same command with `--all` and observe a `== Not ready (prerequisite open) (<n>)` section listing each not-ready bead and no `bd not-ready:` line.
- [ ] Observe that no output row or count row names `needs_sanity`, `needs_dev_fix` or their labels.
- [ ] Run `atm-bd queues` with neither `--phase` nor `--root`, and with both, and observe a usage error and a nonzero exit each time.
- [ ] Run with `--stack` on a fixture whose `origin` remote is a github.com URL and whose stack layer has an open PR based on the wrong branch, and observe that the github collector reports that layer and a `stack_incoherent` row appears; run the same on a fixture whose `origin` is not on github.com and observe that no `gh` command runs.
- [ ] Run without `--stack` and observe `stack: not checked (--stack reads it)`.
- [ ] Run with `--json --state-file <file>` on a fixture with one `needs_dev` row 11 minutes old, one 5 minutes old and one `in_flight` row; observe one JSON object with keys `schema`, `generated_at`, `root`, `integration_branch`, `stack` and `rows`, whose `rows` holds only the 11-minute row with `label` and `next_actor`.
- [ ] Run the same `--json` command again with the same `--state-file` and observe no output; observe that `<file>` lists the reported row as `needs_dev:<id>`.

### Dependencies

**Related:**

- ADR-ABD-0011
- REQ-ABD-0039
- REQ-ABD-0041
- REQ-ABD-0100