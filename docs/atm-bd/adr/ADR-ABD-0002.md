# Decision: atm-bd wheel holding the atm_bd package, the native types, the lite skill and cron, reached through an interim two-wheel layout

**Status:** Approved  
**Version:** 0.3.6  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0002: atm-bd wheel holding the atm_bd package, the native types, the lite skill and cron, reached through an interim two-wheel layout

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0001
- REQ-ABD-0002
- REQ-ABD-0003
- REQ-ABD-0004
- REQ-ABD-0005
- REQ-ABD-0006
- REQ-ABD-0007
- REQ-ABD-0008
- REQ-ABT-0023
- REQ-ABL-0018
- REQ-ABL-0019
- REQ-ABL-0020
- REQ-ABL-0028

**Architecture Decisions:**

- ADR-ABD-0001
- ADR-ABD-0004

### Context

Multiple implementations of ATM hook and cron plumbing are drifting apart: each reads the hook envelope, decides applicability, reads beads, checks the inbox and builds the reply in its own way, and a fix in one does not carry to the others. The first design for #1029 shipped that plumbing as a pure-Python wheel `atm-bd` beside a second wheel, atm-bd-types, which consumers imported as `atm_bd_types`.

**Background:**

Forces: Rand set the target packaging on 2 Dec 2026: atm-bd-types is not a wheel; atm-bd is one wheel holding the console, skill, atm-bd-types crate, cron, scripts and tools. atm-bd-types supplies the typed HookRequest and HookReply and pure validation, and its pyo3 bindings sit behind its `python` feature. The current interim implementation is already one wheel, but its Python package and native module still use `atm_bd_types` and `atm_bd_types._native`; the final package merge remains. The current wheel bundles the lite skill at `atm_bd/assets/skills/atm-bd-lite/`. Extensions need a stub generator for their tests, currently `scripts/stubgen.py`. Existing consumers of `atm_bd_types` move to `atm_bd` at the final merge. The lite cron needs the bd cache now. A hook acts on one bead under a 2.5 s timeout; cron reads many beads and must complete within the CRON_TIMEOUT_MS it declares (30000 ms for the lite cron, REQ-ABL-0028), which ATM enforces. The bd cache can lag the journal by up to 60 s. Beads and code can live in different repos (abd-fht), and worktrees share the main repo's object database. abd-dwb and hxd-b39 found no identical functions across the repos, only shared responsibilities.

**Problem Statement:**

How does atm-bd ship the shared hook, cron and start/stop plumbing, the native types and the lite skill, now and once the console is integrated; how is the plumbing split into modules; and how do hooks and cron read beads and git?

### Decision

Target: atm-bd publishes one wheel on PyPI, `atm-bd` (abi3-py311, built with maturin from `crates/atm-bd-types/pyproject.toml`), with the console script `atm-bd`. The target wheel holds the Python package `atm_bd` and, as `atm_bd._native`, the atm-bd-types crate compiled with its `python` feature; `atm_bd` re-exports those types and the public `bead`, `layer`, `stack`, and `encode_evidence` helpers. The crate atm-bd-types is published on crates.io only, built without the `python` feature. atm-bd-types is not a separate wheel or Python runtime package in the target layout; plug-ins import the shared runtime surface from `atm_bd`.

Interim implementation (current): the merged distribution is one wheel, but the native extension and its Python package still use `atm_bd_types._native` and `atm_bd_types`; `atm_bd` re-exports `bead`, `layer`, `stack`, and `encode_evidence` from that private native module while the broader type surface remains under `atm_bd_types`. The lite skill package data currently lives at `atm_bd/assets/skills/atm-bd-lite/`. These paths describe the transitional code and are distinct from the target layout below.

Initial interim (historical): before the console and the #1029 modules were integrated into atm-bd, two wheels shipped: atm-bd-types (imported as `atm_bd_types`) and atm-bd. Their integration triggered the merge into one atm-bd wheel.

atm-bd is the installer and the CLI. Extensions are built on the atm-bd wheel.

**Key Principles:**

- Each profile owns its task hooks and cron; profiles may use shared plumbing in `atm_bd`.
- The lite skill (today's `plugins/atm-bd-lite/`) ships as package data at `atm_bd/skills/atm-bd-lite/` in the target layout, moved with one git mv. In the current interim wheel it is at `atm_bd/assets/skills/atm-bd-lite/`. `atm-bd install atm-bd-lite --repo <repo>` installs it from the wheel without an atm-bd source checkout.
- The stub generator ships as `atm_bd.stubgen` in the target wheel. In the current interim implementation it is `scripts/stubgen.py`, as build tooling outside the package. Stubs (`py.typed` and `*.pyi`) are generated at build time and ship in the wheel.
- `atm_bd.hook.run(policy)` reads the request, runs the applicability check (REQ-ABL-0020), calls the policy and writes the reply; any exception becomes a refusal carrying the standard error (REQ-ABD-0007).
- `atm_bd.phase` loads the phase config through the Rust parser (REQ-ABT-0023) and gives the task's phase and the main repo; `atm_bd.applies` holds the one applicability rule (REQ-ABL-0020).
- `atm_bd.beads` defines the read port `BeadReader` with two adapters: hooks read through the live `BdCli` under the 2.5 s timeout, and cron reads through `Cache` (REQ-ABD-0008), which moves from orchestration into `atm_bd.beads` now because the lite cron needs it. A bd read failure is refused with one error id and a retry remedy, never not-applicable (REQ-ABD-0005). A hook's inbox read goes through `atm_bd.inbox_clear` (REQ-ABD-0037), not through `BeadReader`.
- `atm_bd.git` runs `sha_exists` locally in the main repo; no hook fetches (REQ-ABD-0006).
- `atm_bd.cron` holds the lite cron: close bottom-up, then assign (ADR-ABD-0004).
- `atm_bd.owner` holds the parent-chain walk, called only by task.assign; `atm_bd.atm` registers and disables hooks and cron per (team, phase, hook) (REQ-ABL-0018, REQ-ABL-0019); `atm_bd.profile` holds the PhaseProfile protocol (REQ-ABD-0004); `atm_bd.cli` provides `atm-bd start` and `atm-bd stop` (REQ-ABD-0001..0003).
- Out of the package: the roster role check, dev-level and difficulty checks, and per-plugin policy.

### Rationale

One package removes three drifting copies, so a fix lands once. One wheel means one release and one install, with no version pairing between a Python wheel and a Rust wheel, and it follows Rand's packaging. Shipping the skill as package data lets a consumer install it from the wheel instead of a repo checkout. Keeping the crate on crates.io without the `python` feature leaves Rust users free of pyo3. Live bd reads suit a hook, which acts on one bead and must not see a lagging cache; the cache suits cron, which reads many beads in about 2 s. Local git calls are enough because worktrees share the main repo's objects and the agent pushes before closing, and they keep a hook inside its timeout. Historically, two wheels let atm-bd ship before the console was integrated, without blocking current atm-bd-types consumers. The current interim single wheel retains the `atm_bd_types` package until the final package merge. Shipping stubgen lets extensions test against the same stubs atm-bd builds.

### Consequences

**Positive:**

- Common hook, cron and start/stop plumbing is available in one package; each profile owns its task hooks and cron.
- One wheel is released and installed, so no compatibility pairing between wheels is needed.
- The lite skill installs from the wheel without a repo checkout.
- Hooks see current bead state rather than a cache up to 60 s behind.
- No hook depends on the network.
- Keeping stub generation in `scripts/` avoids packaging build-only tooling in the runtime wheel, while extensions can still refresh stubs from the repository.

**Negative:**

- Plugins gain a dependency on the `atm-bd` wheel, and a breaking change in `atm_bd` reaches every plugin.
- Every release of the wheel compiles the Rust extension, so a Python-only fix still needs a maturin build.
- The historical two-wheel layout required coordinated releases. In the current interim single wheel, `atm_bd_types._native` remains; the final package merge moves it to `atm_bd._native`.
- At the final package merge, extension code that runs `import atm_bd_types` breaks until it moves to `atm_bd`.
- A busy bd database (dolt's workspace gate) blocks a hook until the agent retries.
- A local sha check sees only commits present in the local repository's objects, so an unpushed or unfetched commit is refused with FIX_EVIDENCE.

### Alternatives Considered

#### Alternative 1: Keep per-plugin code

**Description:**

Each repo keeps its own hook and cron plumbing.

**Pros:**

- No cross-repo dependency.

**Cons:**

- Three copies drift; fixes do not carry.

**Why Rejected:**

It is the drift #1029 exists to remove.

#### Alternative 2: Keep two wheels permanently

**Description:**

The first #1029 layout, kept past the interim: `atm_bd` ships as a pure-Python wheel that depends on a separate atm-bd-types wheel imported as `atm_bd_types`.

**Pros:**

- A Python fix ships without a Rust rebuild.

**Cons:**

- Two wheels must be released and kept compatible.
- Consumers install two packages and the skill still needs a repo checkout.

**Why Rejected:**

Rand ruled that atm-bd-types is not a wheel and that atm-bd is the one wheel; two wheels are kept only until the console is integrated.

#### Alternative 3: Keep `atm_bd_types` as a shim

**Description:**

After the final package merge, keep an `atm_bd_types` compatibility module that re-exports `atm_bd`.

**Pros:**

- Existing imports keep working.

**Cons:**

- A second import name to keep in step.

**Why Rejected:**

After the merge, the extension consumers move to `atm_bd`.

#### Alternative 4: Hooks read the bd cache only

**Description:**

As #1029 first proposed, hooks never call live bd.

**Pros:**

- One reader for hooks and cron.

**Cons:**

- The cache can lag the journal by up to 60 s.

**Why Rejected:**

A hook acts on one bead within 2.5 s and must see its current state; arch-ai chose live reads for hooks.

#### Alternative 5: Fetch before merge-base in hooks

**Description:**

Keep today's git fetch in atm-bd-lite's git_ancestor.

**Pros:**

- Sees branches pushed from other clones.

**Cons:**

- Needs the network inside a hook timeout.

**Why Rejected:**

Worktrees share the main repo's objects and the agent pushes before closing; arch-ai removed the fetch.

### Implementation

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b), revised to one wheel by share/atm-bd/one-wheel-layout.md (ab-lead, 2 Dec 2026; Rand's ruling, direction approved by arch-ai). The current interim implementation is one wheel whose native module and Python package remain `atm_bd_types._native` and `atm_bd_types`, with lite skill data at `atm_bd/assets/skills/atm-bd-lite/`; this describes existing code, not the target. At the final package merge, `crates/atm-bd-types/pyproject.toml` and the `atm_bd_types` package go away; `crates/atm-bd-types/src/python/` stays behind the `python` feature, exposed as `atm_bd._native` and re-exported by `atm_bd`. In release/publish-artifacts.toml the `[[python_packages]]` entry becomes `atm-bd`, built from python/atm-bd/pyproject.toml, and the prerelease verify becomes `pip show atm-bd`. The version check between atm-bd and its extensions is left to separate records. Each profile owns its task.close hook and cron; ADR-ABD-0003 specifies the atm-bd-lite dev/fix flow. Inputs: abd-dwb, hxd-b39, abd-fht, abd-kof.
