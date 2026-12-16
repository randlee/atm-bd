# Phase c intent: atm-bd 0.25.36

## Goal
One shared D2 Gantt phase report for every profile, with its JS and CSS in one place on the site; a profile can override cancel; and the atm-bd repo never starts a phase on out-of-date code.

## Deliverables
- **c-1 shared report** (Rand 12-15 11:15-11:26 items 3-5, on top of #429): lite renders through `atm_bd.phase_report_layout.render`; lite's heredoc layout and lite-*.j2 report templates are deleted; the findings triage table, ratio lines, Deferred and Cancelled sections are in the D2 template; reports regenerated; each reports-index version card lists its phases and the top "Phase reports" section is gone. Readability (Rand 12-15 15:15-15:16): body text 14px or larger in full-contrast ink, sprint titles do not overlap bars, deferred sprints are not drawn as open bars running to `generated_at`.
- **c-2 overridable cancel** (#436, Rand via arch-hex 12-16): `CoreProfile.cancel(ctx, reason)`, today's behaviour as the default, called the way start/stop are.
- **c-3 repo-only phase start check** (Rand 12-16: "Absolutely prohibited" to start on out-of-date code; "This is just for your repo"; "Don't force this onto customers"): `.github/scripts/phase_start.py`, not shipped, refuses an out-of-date tool or profile install and starts without `--override`.

## Out of scope
hexide hook_check, #438 sprint grouping by profile label, #439 embeddable Gantt summary (all 0.25.37); triage templates, requires.toml (#398), lint skill-folder refs, release_reports typed refusal (phase d).

## Budget
Production .py at or under the ratcheted cap (7057); no cap raise.
