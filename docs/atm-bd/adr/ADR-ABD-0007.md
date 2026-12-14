# Decision: Register profile resources through sc-compose drop-ins during rollout

**Status:** Proposed  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-13  

---

## ADR-ABD-0007: Register profile resources through sc-compose drop-ins during rollout

**Status:** Proposed  

### Related Documents

A8 of the approved file-reorganization plan; work tracked in abd-jcrc.3 and abd-734t.

**Requirements:**

- REQ-ABD-0064
- REQ-ABD-0065
- REQ-ABD-0066
- REQ-ABD-0067
- REQ-ABD-0068

### Context

A8 updates atm-bd installation to use sc-compose drop-ins for installed profile templates and formulas, while the sc-compose drop-in release and its integration still need to be verified. ATM task-assignment templates are consumed by ATM and do not use sc-compose drop-ins.

**Problem Statement:**

atm-bd needs sc-compose to resolve installed package resources without losing repository templates or repository-over-package customization during the drop-in rollout.

### Decision

Use one sc-compose drop-in per installed profile to register that package’s template and formula folders. Keep repository copies until drop-in support is tested after the sc-compose release. Keep atm task assign templates in the repository, and rely on sc-compose repository-over-package precedence for same-name templates.

**Chosen Approach:**

A8’s drop-in registration and rollout policy (ANC-123, ANC-137, ANC-138, ANC-139, ANC-140) is captured in REQ-ABD-0064 through REQ-ABD-0068.

**Key Principles:**

- A drop-in registers package resource folders without copying them into the repository.
- Repository copies remain available until post-release support is tested.
- ATM task-assignment templates remain repository files.
- A repository template wins over an installed package template with the same name.

### Rationale

This keeps the current repository resource path available during the release transition, while allowing sc-compose to resolve package resources after drop-in support is verified. ATM task assignment remains on a repository-relative template path because ATM does not consume sc-compose drop-ins.

**Benefits:**

- Installed package templates and formulas can be registered with sc-compose.
- Existing repository copies remain available during rollout.
- Repository template customization and ATM task assignment continue to resolve from the repository.

**Trade-offs:**

- Repository copies remain duplicated until support is tested after release.
- Installation writes per-profile drop-in configuration that must remain synchronized with installed packages.

### Consequences

A8 code must implement registration, retain copies through the post-release test, prove same-name repository precedence, and leave ATM task-assignment templates in the repository.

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

Use package resources immediately and remove the repository copies before post-release verification.

**Pros:**

- Avoids duplicate resource copies sooner.

**Cons:**

- Removes the current source before sc-compose drop-in support has been tested after release.

**Why Rejected:**

ANC-140 requires repository copies to remain until that test.

#### Alternative 3: Move ATM task-assignment templates into drop-ins

**Description:**

Register ATM task-assignment templates with sc-compose and pass them to atm task assign from the package.

**Pros:**

- Would centralize all templates with profile resources.

**Cons:**

- ATM does not read sc-compose drop-ins.

**Why Rejected:**

ANC-123 keeps these templates in the repository and uses repository-root-relative paths.