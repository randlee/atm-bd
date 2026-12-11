# #143 QA re-check evidence

## Scope

- Lite task.close H8 only.
- Restored shared/core hooks, cron code and records from origin/develop, including ADR-ABD-0004 and REQ-ABL-0028 byte-for-byte.
- Kept Lite cron records and other close records still referenced by the shared architecture.
- Removed the superseded Lite close policy test and task-close diagram: `plugins/atm-bd-lite/tests/test_close_policy.py`, `plugins/atm-bd-lite/diagrams/task-close.d2`.

## Records

- H8 requirement: `docs/atm-bd-lite/requirements/REQ-ABL-0033.md`.
- H8 size limit: `docs/atm-bd-lite/requirements/REQ-ABL-0010.md`.
- Restored records, including ADR-ABD-0004 and REQ-ABL-0028, match origin/develop byte-for-byte.

## Raptor and Jev

- Raptor import: `.sc/judge-jev/abd-1ua-66/raptor-import.json` — 97 files, 97 records, 0 issues.
- REQ-ABL-0033: three current quality runs under `.sc/judge-jev/abd-1ua-66/REQ-ABL-0033-h8-msg-v2-r*.json`; gate `REQ-ABL-0033-h8-msg-v2-gate.json` — pass, three yes verdicts, lowest median 0.84.
- REQ-ABL-0010: three quality runs under `.sc/judge-jev/abd-1ua-66/REQ-ABL-0010-h8-lines-r*.json`; gate `REQ-ABL-0010-h8-lines-gate.json` — pass, three yes verdicts, lowest median 0.79.
- ADR-ABD-0002: accepted runs are under `.sc/judge-jev/fix/abd-1ua-66-ADR-ABD-0002/`; lowest median 0.97.
- Definition doctor: `.sc/judge-jev/abd-1ua-66/definition-doctor-final.json` — 0 errors.

## Verification

- `just test`: 25 passed.
- Pinned Python suite with `ATM_TEST_BD` set: 411 passed, 9 skipped.
- H8 implementation plus launcher: 96 lines total.
- The focused H8 tests use a controlled clock and cover titled and title-less ready beads (10 passed). Ruff check and format check pass; `just test` passes 25 Rust tests.
