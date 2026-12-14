## Sprint report

The duplicate core phase report layout and HTML template have been deleted, along with the packaging row, render test, three HTML fixtures, and stale pointer. The `phase_report.py` collector remains. REQ-ABD-0052 now uses the repository's `[project].version`; REQ-ABD-0081 covers the report folder/check, cancellation report, pinned versions, venv selection, and no downgrade. ANC-148 is excluded from this dev item with the approved reason: rp-1 changes no prerelease production, consumption, or release-gate behavior; it only cites ANC-148 as a constraint. The new ANC-149 records Rand's approved 09:43 quote about reporting cancelled phases.

The source file labels rulings 1–3 and G7 as relays; they are not presented as direct quotations or anchored in rp-1.

## Existing generated report excerpt

Captured from `site/reports/v0.25.20/atm-bd-lite/phase-r2/sprint-abd-phase-r2.end-fixes.html`, generated 2026-12-14T02:39:21.229684Z:

> Outcome: cancelled — `abd-phase-r2.end-fixes.fix2-triage` (description: “Triage every finding filed by abd-phase-r2.end-fixes.fix2-qa into as few fixes as possible.”)
>
> Remedy: Two defects found at r2 phase end. (1) `queue_warnings` used the wrong template root, causing “template not found: templates/land-assignment.xml.j2.” (2) `atm task close abd-phase-r2.end-land_stack` was refused with `FIX_EVIDENCE` even though it was a land step; the correction was to apply that check only to fix beads.
>
> Root cause of the land-stack refusal: the lead closed the land step with free text and then `{ "fixed": sha }`, not with the `head`/`sha` field the check reads; the check was correct.

## Tests

- `cargo test`: 28 passed, 0 failed.
- Python CI command: 495 passed, 2 skipped.
- `ruff check .`: passed from `crates/atm-bd-types`.
- CI Ruff format check: 116 files already formatted.
- Line budget: 5,700 + 464 = 6,164 lines (budget 6,393).
