# Requirement: atm-bd compile runs the alignment compiler on a profile

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-08  
**Owner:** Rand Lee  

---

## REQ-ABD-0040: atm-bd compile runs the alignment compiler on a profile

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST run the alignment compiler on the current directory when the current directory's `profile.toml` has `name = "<profile>"`.
- In every other case, `atm-bd compile <profile>` MUST run the alignment compiler on the package folder of the installed profile named `<profile>`.
- The compiler MUST report a failure for each formula under `formulas/` that does not render with `sc-compose --strict` from the `examples` in its header.
- The compiler MUST report a failure for each poured step that has no `stage:` label.
- The compiler MUST report a failure for each poured step whose assignment template does not render with the step's metadata.
- The compiler MUST report a failure for each assignment template whose rendered text has no fenced `atm task close` command.
- The compiler MUST report a failure for each fenced `atm task close` command whose close template does not render with that command's `--vars`.
- The compiler MUST run the profile's `skills/<profile>/scripts/task.close.py` on each close that renders.
- The compiler MUST report a failure for each close on which that hook returns a result other than `handled` or `not-applicable`.
- The compiler MUST validate each `send` request in the hook's reply against the `WriteRequest` schema of the contract that `atm api spec` prints in the same run.
- The compiler MUST report a failure for each edge of each `diagrams/*.yaml` that has no passing test in a test file that loads that diagram.
- `atm-bd compile <profile>` MUST exit 1 when the compiler reports any failure.

**MUST NOT statements:**

- The compiler MUST NOT read the atm contract from a stored file.

### Rationale

Every prompt a profile ships must send only template messages, and every close it asks for must be one the profile's own close hook accepts. The compiler checks this the way an agent would meet it: pour each formula, render each assignment, take the close commands out of it, render each close and give it to the real hook. The atm contract comes from the installed atm each run, so the check follows the atm that will receive the messages.

### Success Criteria

**Acceptance Criteria:**

- [ ] On the reference copy of the hexide-bd-lite plugin, `atm-bd compile hexide-bd-lite` prints the same 100 `ok` lines as the reference `chain.sh` and exits 0.
- [ ] With one close template of that copy changed to use an undefined variable, `atm-bd compile hexide-bd-lite` prints a `FAIL` line for each close that uses it and exits 1.
- [ ] Run in a directory whose `profile.toml` has `name = "atm-bd-lite"`, `atm-bd compile atm-bd-lite` runs the compiler on that directory.
- [ ] Run elsewhere, `atm-bd compile atm-bd-lite` runs the compiler on the folder of the installed `atm_bd_lite` package.
- [ ] `atm-bd compile <name>` for a name no installed profile has exits 1 with one `PLUGIN_UNAVAILABLE` line that names the profile and `atm-bd install <name>`.
- [ ] The compiler's files in the wheel contain no copy of the atm contract.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0038

### Implementation Notes

Source: Rand Lee, 7 Dec 2026 (via hex-lead), verbatim: "yes, have ab-lead@atm-bd port the compiler and any records defining its behavior. you can keep a copy local to validate/compare to the atm-bd verion to insure it works the same." Name `atm-bd compile <profile>` (Rand). Bead abd-1ua.92 (ab-lead, 8 Dec 2026), which includes bead abd-1ua.90 (validate hook replies against the installed atm's contract, read with `atm api spec` on every run, never pinned or stored). The compiler is hex-lead's reference (`chain.sh`, `close.sh`, `closes.jq`, fake `bd`, `atm` and `git`), copied unchanged except the three hexide-specific parts the bead names: the `plugins/hexide-bd/` template prefix (now any `plugins/<name>/`), the `task_close_hook_impl.py` entry (now the profile's registered `task.close.py`) and the fixed `bo-3`/`bo` task and phase values (now neutral fixture values). Run-time tools: `sc-compose`, `jq`, `atm`, the profile's `pytest`, and `yq` and `check-jsonschema` fetched by `uvx` (ab-lead, 8 Dec 2026: no new dependency). `atm-bd verify` does not run the compiler (ab-lead, 8 Dec 2026).

### Related Documents

**Requirements:**

- REQ-ABD-0036
- REQ-ABD-0038
