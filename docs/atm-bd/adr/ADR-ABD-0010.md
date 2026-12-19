# Decision: One core router and profile-owned routes

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-17  

---

## ADR-ABD-0010: One core router and profile-owned routes

**Status:** Approved  

### Related Documents

Amendment 2026-12-18 (version 1.1.0): Rand Lee's 2026-12-18 ruling (fix bead abd-phase-d.8.d8-r5-fix) reduces the router to match, validate and call. It removes the typed `_` fallback row, the refusal of untyped requests with a running-phase task ID, and the router's Beads read and phase/stage gates; scripts read any beads they need themselves.

### Context

ATM task assignment, start and close hooks repeated profile selection and request validation in each profile, so each profile had to keep the same dispatch consistent. Two profiles can serve different phases in the same repository, and ATM registration requires a phase, so routing must select the right profile without multiple registrations judging a request. The router is shared by every profile, so it cannot know any profile's stages, bead rules or certification logic.

### Decision

Use one router in atm-bd core. Each profile declares its route table in `profile.toml`, and owns the models and scripts named by its rows. The router follows this specification:

```text
route(req):
    row = table[(req.hook, template_type)]     # match: hook + template type (+ template phase == this phase)
    if no row: return not_applicable
    vars = row.model.validate(template_vars)   # pydantic
    if invalid: return validation_error
    return row.script(req, vars)               # call the hook; self-certify lives in the close script
```

A request without a template type, or whose template phase differs from the registration's phase, has no row and is not applicable. The router reads no beads and checks no stage; a script is `run(req, vars)` and reads any beads it needs itself.

Register the same router entry (`route_hook.py`) once per hook and phase. The entry re-executes under the profile's Python, intercepts `doctor` and calls each routed module's `doctor()`, adding a warning finding "doctor not implemented" for a module without one. A hook exception becomes the refusal "hook failed: <error>; retry". Remedy text is serialized with the request's hook (atm-bd#495).

### Rationale

The common router owns only the shared match, validation and dispatch, while profiles keep every decision that depends on their stages or beads. Using the template's phase selects the table for each profile; checking it against the per-phase registration avoids two registrations judging the same request.

Rejected alternatives:

- **Profile-owned routing:** each profile repeats the same dispatch and validation, preserving duplication and the risk of divergence.
- **One registration for the repository:** ATM requires `--phase` for hook registration, so it cannot express that registration.
- **Router-owned Beads read and phase/stage gates (version 1.0.0):** the router would have to know profile stages and QA rules, which a router shared by every profile cannot know.
- **A typed `_` fallback row and refusal of untyped running-phase IDs (version 1.0.0):** these add router behaviour outside match, validate and call; a request with no matching row is not applicable.

### Consequences

Positive: matching and validation are shared, the router stays free of profile knowledge, and profiles provide their own typed message models and scripts. Different profiles can run for different phases in one repository, and every routed module answers doctor.

Negative: each script that needs beads must read them itself, so bead reads and their failure handling are repeated across scripts. Untyped requests are no longer refused with a template remedy, and each registered phase invokes the router before nonmatching phases return not-applicable.
