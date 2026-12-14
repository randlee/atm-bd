# Decision: Register profile resources through sc-compose drop-ins during rollout

**Status:** Proposed  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-13  

---

## ADR-ABD-0007: Register profile resources through sc-compose drop-ins during rollout

**Status:** Proposed  

### Related Documents

A8 of the approved file-reorganization plan; work tracked in abd-jcrc.3 and abd-734t. Version 0.2.0 source: the G7 plan (`plan-final-reports-and-pinning.md`, G7-3 and "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361), and REQ-ABD-0070 v0.2.0.

**Requirements:**

- REQ-ABD-0064
- REQ-ABD-0065
- REQ-ABD-0066
- REQ-ABD-0067
- REQ-ABD-0068
- REQ-ABD-0070
- REQ-ABD-0071

### Context

A8 updates atm-bd installation to use sc-compose drop-ins for installed profile templates and formulas, while the sc-compose drop-in release and its integration still need to be verified. ATM task-assignment templates are consumed by ATM, which does not read sc-compose drop-ins, so ATM needs a real template path. Under the G7 install layout (REQ-ABD-0070 v0.2.0) the assignment and close `.j2` templates live only in the profile's wheel, while roles, formulas and `policy.toml` keep one repository copy under `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/`.

**Problem Statement:**

atm-bd needs sc-compose to resolve installed package resources without losing the repository formula copies or repository-over-package customization during the drop-in rollout, and ATM needs a template path it can open without drop-ins.

### Decision

Use one sc-compose drop-in per installed profile to register that package’s template and formula folders. Keep the repository formula copies under `.atm-bd/<profile>/formulas/` or `.atm-bd/<profile-base>/formulas/` until drop-in support is tested after the sc-compose release. Keep the assignment and close `.j2` templates only in the profile's wheel: the profile cron passes `{{ templates }}`, the templates folder of the wheel that the profile's `SKILL.md` version selects, and each `atm task assign` call names its template under that folder. Rely on sc-compose repository-over-package precedence for same-name templates.

**Chosen Approach:**

A8’s drop-in registration and rollout policy (ANC-123, ANC-137, ANC-138, ANC-139, ANC-140) is captured in REQ-ABD-0064 through REQ-ABD-0068.

**Key Principles:**

- A drop-in registers package resource folders without copying them into the repository.
- Repository formula copies remain available until post-release support is tested.
- ATM task-assignment templates stay only in the profile's wheel and are named by a path under `{{ templates }}`.
- A repository template wins over an installed package template with the same name.

### Rationale

This keeps the repository formula path available during the release transition, while allowing sc-compose to resolve package resources after drop-in support is verified. ATM task assignment uses a real path under the wheel's templates folder because ATM does not consume sc-compose drop-ins, and the G7 layout writes no assignment or close template into the repository.

**Benefits:**

- Installed package templates and formulas can be registered with sc-compose.
- Existing repository formula copies remain available during rollout.
- Repository template customization still wins over a same-name package template.
- ATM task assignment resolves templates from the wheel version that `SKILL.md` pins, so the templates match the installed code.

**Trade-offs:**

- Repository formula copies remain duplicated until support is tested after release.
- A consumer repository cannot edit the assignment and close templates in place; changing them needs a new wheel release.
- Installation writes per-profile drop-in configuration that must remain synchronized with installed packages.

### Consequences

A8 and G7 code must implement registration, retain formula copies through the post-release test, prove same-name repository precedence, and pass `{{ templates }}` so ATM task assignment names templates in the profile's wheel.

### Alternatives Considered

#### Alternative 1: Keep repository copies as the only resource source

**Description:**

Continue copying all formula and template resources into the repository without registering package folders.

**Pros:**

- Uses the current repository lookup path.

**Cons:**

- Does not exercise the released sc-compose drop-in support for installed package resources.

**Why Rejected:**

A8 is specifically to register installed package template and formula folders with sc-compose.

#### Alternative 2: Remove repository copies with the initial drop-in change

**Description:**

Use package formulas immediately and remove the repository formula copies before post-release verification.

**Pros:**

- Avoids duplicate resource copies sooner.

**Cons:**

- Removes the current formula source before sc-compose drop-in support has been tested after release.

**Why Rejected:**

ANC-140 requires repository formula copies to remain until that test (REQ-ABD-0066).

#### Alternative 3: Move ATM task-assignment templates into drop-ins

**Description:**

Register ATM task-assignment templates with sc-compose and pass them to atm task assign from the package.

**Pros:**

- Would centralize all templates with profile resources.

**Cons:**

- ATM does not read sc-compose drop-ins.

**Why Rejected:**

ATM cannot resolve a drop-in, so ANC-123 requires a real template path; G7-3 supplies it as a path under `{{ templates }}`, the wheel's templates folder (REQ-ABD-0068).