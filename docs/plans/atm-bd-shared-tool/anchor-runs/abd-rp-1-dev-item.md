# rp-1: delete the duplicate core phase report; records

## Description

Plan text, copied verbatim from /Users/randlee/.config/atm/share/atm-bd/plan-final-reports-and-pinning.md (atm-bd section), revised by arch-hex 13 Dec after the plan gate:

#### Sprint A

- **abd-to91: delete the duplicate core phase report.** Delete `phase_report_layout.py` (674 lines), `report_templates/phase-report.html.j2` (486), the `pyproject.toml:45` row, its render test and 3 fixture HTMLs, and the pointer at `phase_report.py:4`. The collector `phase_report.py` stays. The ratchet at `ci.yml:215` goes from 6158 to 5484, and is lowered again after C.
- **REC: records (ruling 3).**
  - One anchor in Rand's words: rulings 1–3, the 09:43 quote, and the G7 rulings of 10:44–12:10.
  - Amend REQ-ABD-0052 from `v<atm-bd-version>` to the repository's version.
  - Add one REQ covering the report folder, the check, cancel and pinned versions.
  - Cite ANC-148 (keeps "not a release gate", ruling 8). It does NOT assert ANC-025, 055 or 146: those are r2-1's A2/A6 records, and rp only follows them. Jev PASS ids are required. About 15 minutes.


Governing anchors (statements copied verbatim):
- ANC-148: atm-bd prereleases exist for hexide-bd to build and test against, and for atm-bd to verify atm-bd-lite under actual phase conditions; a prerelease is not a release gate.

Deliverables named for New Ids: this sprint adds REQ-ABD-0081 (the report folder and check, cancel, pinned versions, venv selection and no downgrade) in docs/atm-bd/requirements/REQ-ABD-0081.md, amends REQ-ABD-0052, and adds one anchor in Rand's words to docs/plans/atm-bd-shared-tool/anchors.json. Every record gets a judge-jev PASS id. Translation note: this sprint does not edit ci.yml; the phase end sets the exact budget (root design, decision 1).
Does not close: G2, G3a, G6 (rp-2), G7 (rp-3).

## Acceptance criteria

rp-1: dev gate passes on ANC-148 and the new anchor; judge-jev PASS ids for REQ-ABD-0052 (amended), REQ-ABD-0081 and the anchor; phase_report_layout.py, report_templates/phase-report.html.j2, the pyproject.toml:45 row, its render test, its 3 fixture HTMLs and the phase_report.py:4 pointer are deleted; phase_report.py stays; python and rust CI green. Validation: cargo test, pytest crates/atm-bd-types/tests/python, python3 .github/scripts/line_budget.py (count reported).
