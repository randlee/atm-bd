# task.close — `atm-bd-task-hook.py`

Closes an owned lite-stage bead with evidence, or gives it back. The hook reads the bead and stage first; any stage outside dev/fix/qa/land returns not-applicable before phase-file access or `bd`. One `bd dep tree <task> --max-depth 50 --json` call supplies the task's phase label and parent walk. The label selects its phase file; the file's root must lie on the bead's `parent-child` path. The hook ignores unrelated phase files and opens the cache for the matched phase, not the closing agent's session. A non-assignee close proceeds with a warning in the close message. At most one write. A completed re-close of an already closed bead revalidates the transition and returns only its close action, without a bead write; ATM checks that the task remains active. Reads: bead and stage, the labeled phase file, one ownership view, the ledger (stack bead), and poured finding beads; refreshes the finding beads first. Writes nothing to the ledger; assigns nothing; creates nothing.

What the agent did before calling close is in its template's fenced blocks (dev: stack block; QA: pour block). The hook verifies the result of those blocks; it never performs them.

```mermaid
flowchart TD
    A([task.close]) --> B{bead stage is dev/fix/qa/land?}
    B -- no --> NA[not-applicable]
    B -- yes --> L{task row has a lite phase label and root matches parent walk?}
    L -- no matching lite root / non-task --> NA
    L -- bd error or labeled lite root missing --> ROWN[refused CACHE_UNAVAILABLE / PHASE_UNREADABLE]
    L -- yes --> G{outcome valid?}
    G -- no --> R1[refused BEAD_NOT_FOUND / REQUEST_INVALID]
    G -- yes --> O{caller is assignee?}
    O -- no --> W[add warning to close message]
    O -- yes --> S{status in_progress or closed?}
    W --> S
    S -- no --> R3[refused BEAD_CLOSED / BEAD_NOT_READY]
    S -- yes --> T{transition = outcome × stage}
    T -- GIVE_BACK --> RS{in_progress and reason present?}
    RS -- no --> R4[refused CLOSE_REASON_EMPTY]
    RS -- yes --> W1[write reopen, guarded] --> H1[handled: close --template refuse --vars reason]
    T -- WORK_CLOSE --> RP{report present, ledger has layer for work.branch?}
    RP -- no --> R5[refused CLOSE_REPORT_NOT_INLINE / STACK_NOT_RECORDED]
    RP -- yes --> B{work branch contains named base?}
    B -- no --> RBASE[refused BRANCH_MISSING_BASE]
    B -- yes --> W2[if in_progress write close with layer evidence] --> H2[handled: close --template dev-close --vars layer]
    T -- QA_PASS --> V1{verdict valid, sha == target head?}
    V1 -- no --> R6[refused QA_VERDICT / QA_NOT_ON_STACK / QA_NOTHING_TO_REVIEW]
    V1 -- yes --> W3[if in_progress write close with sha] --> H3[handled: close --template qa-pass --vars sha]
    T -- QA_FINDINGS --> V2{verdict valid, sha matches, findings refreshed,<br/>every blocking finding poured and blocking the sprint bead,<br/>every non-blocking one blocking the phase bead?}
    V2 -- no --> R7[refused QA_VERDICT / QA_NOTHING_TO_REVIEW / QA_NOT_ON_STACK / FINDINGS_NOT_POURED / CACHE_UNAVAILABLE]
    V2 -- yes --> W4[if in_progress write close with sha + finding ids] --> H4[handled: close --template qa-findings --vars sha, ids]
    T -- LAND --> V3{valid merged SHA?}
    V3 -- no --> R8[refused LAND_EVIDENCE]
    V3 -- yes --> W5[if in_progress write close with merge SHA] --> H5[handled: close --template land-close --vars sha]
```

## Transitions (one row per match arm)
| id | transition | outcome | stage | hook checks | write | returns |
|---|---|---|---|---|---|---|
| T-CLOSE-01 | GIVE_BACK | refused, cancelled | dev, fix, qa, land | reason present | reopen: open, assignee '' (guarded) | `atm task close --template <refuse> --vars reason` |
| T-CLOSE-02 | WORK_CLOSE | completed | dev, fix | report present; ledger has a layer for `work.branch`; if the layer names a base, `work.branch` contains it | close, evidence = layer (branch, head, pr, base) | `atm task close --template <dev-close> --vars layer` |
| T-CLOSE-03 | QA_PASS | completed | qa, no findings | checked_bead present; verdict sha == target layer head | close, evidence = sha | `atm task close --template <qa-pass> --vars sha` |
| T-CLOSE-04 | QA_FINDINGS | completed | qa, findings | checked_bead present; sha matches; each blocking finding's poured bead exists and blocks the sprint bead; each non-blocking one blocks the phase bead | close, evidence = sha + finding ids | `atm task close --template <qa-findings> --vars sha, ids` |
| T-CLOSE-05 | LAND | completed | land | report contains one fenced JSON block with a 40-hex merged SHA | close, evidence = merge SHA | `atm task close --template <land-close> --vars sha` |

For T-CLOSE-02 through T-CLOSE-05, an already closed bead skips the write and returns the same validated close action. T-CLOSE-01 refuses a closed bead.

Target layer (T-CLOSE-03/04): the layer recorded for the bead named by the QA bead's `checked_bead`. If it is missing, refuse QA_NOTHING_TO_REVIEW with the QA bead id and the missing field before looking up the checked bead. Findings are matched to beads by the id the pour returned, listed in the QA report.

## Facts
| fact | lookup |
|---|---|
| profile, templates, root | lite phase files; the root found on the bead's tree selects the phase |
| task type, phase label, and parent-child ancestry | bead stage is read first; one `bd dep tree <task> --max-depth 50 --json`; the task's label selects the phase file; `blocks` edges do not establish ownership |
| bead status, assignee, stage, work.branch, stack_bead, blockers, checked_bead | cache.get(bead) |
| ledger layers | cache.get(stack_bead) |
| poured finding beads and their blocks | cache.refresh once (finding ids + sprint bead, + phase bead if any finding is non-blocking), then cache.get(id) per finding id in the report |
| outcome, report, reason, verdict | ATM request |

## Errors
| code | owner | fix |
|---|---|---|
| STACK_NOT_RECORDED | dev | "<branch> is not on the ledger. Run the stack block in your task, then close again." |
| CLOSE_REPORT_NOT_INLINE / CLOSE_REASON_EMPTY | dev | "Run `atm task close <bead> <outcome> --stdin` with the report (or reason)." |
| BRANCH_MISSING_BASE | dev | "Rebase <branch> onto <base>, then close again." |
| BEAD_CLOSED | dev | "<bead> is already closed and cannot be given back." |
| BEAD_NOT_READY | dev | "<bead> is <status>; `atm task start` it first." |
| QA_VERDICT | qa | "End the report with one fenced block {\"verdict\": PASS or FINDINGS, \"sha\": …, \"findings\": [{\"id\": …, \"blocking\": true or false}]}." |
| LAND_EVIDENCE | lead | "Include one fenced JSON block with merged and a 40-hex merge SHA." |
| QA_NOT_ON_STACK | qa | "Your verdict is for <sha>; <branch> is at <head>. Review <head>, then close again." |
| FINDINGS_NOT_POURED | qa | "Findings <ids> are not poured or do not block <sprint>. Run the pour block, then close again." |
| PHASE_UNREADABLE | lead | "The phase file <path> is missing key <key> or could not be read." |
| QA_NOTHING_TO_REVIEW, REQUEST_INVALID, BEAD_NOT_FOUND, BEAD_RACED, CACHE_UNAVAILABLE | lead | "Not yours to fix: <what failed>. The lead has it." |
