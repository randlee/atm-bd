# #143 QA re-check evidence

## Records

- New H8 close-hook requirement: `docs/atm-bd-lite/requirements/REQ-ABL-0033.md` (fresh ID; replaces no existing requirement).
- Architecture decision: `docs/atm-bd/adr/ADR-ABD-0002.md`.

## Raptor

- Import report: `.sc/judge-jev/abd-1ua-66/raptor-import.json` — 63 files, 63 records, 0 issues. The restored cron records are `docs/atm-bd/adr/ADR-ABD-0004.md` and `docs/atm-bd-lite/requirements/REQ-ABL-0028.md`.
- Full imported index: `.sc/judge-jev/abd-1ua-66/raptor-index.json`.

## Jev

- REQ-ABL-0033: three quality runs in `.sc/judge-jev/abd-1ua-66/REQ-ABL-0033-accepted-r1.json`, `REQ-ABL-0033-accepted-r2.json`, and `REQ-ABL-0033-accepted-r3.json`; gate report `REQ-ABL-0033-gate.json` — pass, three `yes` verdicts, lowest median confidence 0.88.
- ADR-ABD-0002: runs in `.sc/judge-jev/fix/abd-1ua-66-ADR-ABD-0002/current-r1.json`, `current-r2.json`, `current-r3.json`; accepted median 0.97 (entry in `.sc/judge-jev/accepted.jsonl`).
- Definition doctor: `.sc/judge-jev/abd-1ua-66/definition-doctor-final.json` — 0 errors, 334 legacy warnings; no errors for the new record's definitions.
