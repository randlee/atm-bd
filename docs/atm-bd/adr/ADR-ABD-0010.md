# Decision: One core router and profile-owned routes

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-17  

---

## ADR-ABD-0010: One core router and profile-owned routes

**Status:** Approved  

### Context

ATM task assignment, start and close hooks repeat profile selection, request validation, bead reads and stage checks in each profile. This duplication makes profiles responsible for keeping the same gates consistent. Two profiles can serve different phases in the same repository, and ATM registration requires a phase, so routing must select the right profile without multiple registrations judging a request.

### Decision

Use one router in atm-bd core. Each profile declares its route table in `profile.toml`, and owns the models and scripts named by its rows. The request template supplies phase and type; the router selects an exact hook/type row or the typed `_` fallback, validates its variables, performs one Beads read for the task and model-declared IDs, checks phase and stage, and calls the selected script in-process. A missing or mismatched bead is not applicable; a failed read is refused.

Register the same router once per hook and phase. A registration returns not-applicable when the template phase differs from its envelope phase. Route rows have neither `bead` nor `refs` fields; every route reads the task, with any additional IDs supplied by the model.

Untyped requests whose task ID has a running phase prefix are refused with a request to use that stage's template, without a Beads read. Other untyped requests are not applicable. The identified template/bead phase mismatch and untyped-call edge cases remain for later study; this decision adds no further refusals for them.

### Rationale

The common router owns the shared match, validation and phase/stage gates once while profiles keep their distinct decisions. Using the template's phase selects the table for each profile; checking it against the per-phase registration avoids two registrations judging the same request. The model supplies all additional IDs before the one read, avoiding a dependent second read.

Rejected alternatives:

- **Profile-owned routing:** each profile repeats the same dispatch, validation and bead gates, preserving duplication and the risk of divergence.
- **One registration for the repository:** ATM requires `--phase` for hook registration, so it cannot express that registration.
- **A row-level `refs` or `bead` option:** these add special read paths; the model can supply additional IDs for the same read and every route reads its task.
- **Treating `_` as an untyped fallback:** `_` is for typed templates with a common model and script; untyped phase tasks instead need an explicit template remedy without reading Beads.

### Consequences

Positive: routing gates and the Beads read are shared, while profiles can provide their own typed message models and in-process decisions. Different profiles can run for different phases in one repository.

Negative: profiles must maintain route declarations and model-compatible templates, and each registered phase invokes the router before nonmatching phases return not-applicable. The template/bead phase mismatch and untyped-call false-block edge cases remain open for study.