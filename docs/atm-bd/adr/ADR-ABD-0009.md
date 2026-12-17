# Decision: Pydantic validation for orchestration models

**Status:** Proposed  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** atm-bd  
**Decision Date:** 2026-12-17  

---

## ADR-ABD-0009: Pydantic validation for orchestration models

**Status:** Proposed  

### Context

Multiple profiles need to validate orchestration data, including bead records and template variables. Their hooks previously repeated validation and routing logic. The signed phase-d design calls for one validation layer and no duplicate code while retaining types already owned by Rust.

### Decision

Use Pydantic models as the single validation layer for orchestration data. Keep the existing Rust-owned types in Rust rather than duplicate those types as Pydantic models.

### Rationale

One model per data shape lets the shared router validate data before invoking a profile's script. The same models can validate bead records and export JSON schemas without separate copies of the same validation logic.

### Consequences

**Positive:** Shared models give the router and phase validation a common definition of each orchestration data shape, and the models can produce JSON schemas.

**Negative:** The atm-bd wheel must include Pydantic version 2 or later, adding a runtime dependency to the distribution.

### Alternatives Considered

#### Alternative 1: Validation in each profile's hook scripts

**Description:** Each profile validates input inside its scripts.

**Why Rejected:** The same gates and shape checks would remain duplicated across profiles and scripts, contrary to the zero-duplicate design.

#### Alternative 2: Duplicate Rust-owned types in Pydantic

**Description:** Define a second Pydantic representation of types already owned by Rust.

**Why Rejected:** The phase-d contract keeps those types owned by Rust and rules out duplicating them.
