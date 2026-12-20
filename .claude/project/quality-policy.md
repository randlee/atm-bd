# Repository Quality Policy

This file contains repository-specific QA policy. Reusable agents and skills
read this file rather than embedding repository names, commands or
exceptions in their own prompts. It is per repository, not per profile.

## Repository Baseline

- Default comparison branch: `develop`
- Requirements: `docs/atm-bd/requirements/REQ-*.md`
- ADRs: `docs/atm-bd/adr/ADR-ABD-NNNN.md`
- Plans: `docs/plans/phase-<phase>/` (bead index and DAG page)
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
| Plan directory | `docs/plans/phase-<phase>/` | `docs/plans/phase-b/` |
| Phase branch | `integrate/phase-<phase>`, cut from `develop` | `integrate/phase-b` |
| Sprint branch | `sprint/<phase>-<n>-<slug>` | `sprint/b-1-verify-bead-models` |
| Fix layer | `fix/<phase>-<n>-r<k>` | `fix/rp-2-r1` |

## Governed Interfaces

None declared.

## Repository Rules

Rand, 2026-12-19. Every role and every phase, including hotfix phases, follows these.

- Hook and cron code is off limits. A phase or hotfix changes it only when
  the phase is explicitly about hook or cron behaviour. A finding or a fix
  that needs a hook or cron change in any other phase is filed for a
  separate phase, never fixed in place.
- Scope is the request. A hotfix fixes the issue it was requested for. A
  trivial defect found on the way is fixed in it; a major one is filed
  and handled in a separate phase.
- Release from `main` only: `develop` -> release branch -> `main`, then
  publish from `main`. The release equals its prerelease bytes, or the
  version is bumped.
- A hotfix PR carries its version bump and its release reports.

## Repository Exceptions

None.
