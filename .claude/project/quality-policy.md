# Repository Quality Policy

This file contains repository-specific QA policy. Reusable agents and skills
read this file rather than embedding repository names, commands or
exceptions in their own prompts. It is per repository, not per profile.

## Repository Baseline

- Default comparison branch: `develop`
- Requirements: `docs/atm-bd/requirements/REQ-*.md`
- ADRs: `docs/atm-bd/adr/ADR-ABD-NNNN.md`
- Plans: `plans/phase-<phase>/` (bead index and DAG page)
- Developer roster: `.atm.toml` and the ATM roster (`atm members --team
  atm-bd`) are authoritative for live identities.

## Reviewer Policy

- Sprint QA: `ab-quality` (role `quality-mgr`), checking the PR record by
  record, with the development gate run through `anchor-sprint-review`
- Fix verification: the reviewer that filed a finding verifies its fix,
  scoped to that finding
- Plan review: `plan-scope-reviewer`, plus `anchor-plan-review` at the
  planning gate
- Records (REQ, ADR): judge-jev PASS before the PR
- Every QA round requires an open PR; the rendered report is posted to it,
  and a PASS requires every CI check green on the head

## Validation Policy

- Lint: `just lint`
- Tests: `just test` and `just wheel-test`
- CI: `.github/workflows/ci.yml` (rust, python, clean-install,
  line-budget, release-tooling, diagram-pages)

## Plan Naming

| Thing | Form | Example |
|---|---|---|
| Phase id | lower case, in order `a`, `b`, `c` ... `z`, `aa`; earlier phases keep their names | `b` |
| Plan directory | `plans/phase-<phase>/` | `plans/phase-b/` |
| Phase branch | `integrate/phase-<phase>`, cut from `develop` | `integrate/phase-b` |
| Sprint branch | `sprint/<phase>-<n>-<slug>` | `sprint/b-1-verify-bead-models` |
| Fix layer | `fix/<phase>-<n>-r<k>` | `fix/rp-2-r1` |

## Governed Interfaces

None declared.

## Repository Exceptions

None.
