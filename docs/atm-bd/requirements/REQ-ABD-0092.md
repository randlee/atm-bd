# Requirement: Install keeps locally changed files unless given --overwrite, and warns about each

**Status:** Draft  
**Version:** 1.0.0  
**Created:** 2026-12-19  
**Last Updated:** 2026-12-19  
**Owner:** Rand Lee  

---

## REQ-ABD-0092: Install keeps locally changed files unless given --overwrite, and warns about each

**Status:** Draft  

### Requirement Statement

`atm-bd install` tracks every file it writes into a repository, so that a consumer's local change survives a reinstall or upgrade and is reported until it is resolved (ADR-ABD-0012). The files that install never touches under REQ-ABD-0074 are the consumer's own, so install never warns about or replaces them. This record replaces REQ-ABD-0058, REQ-ABD-0062 and REQ-ABD-0072.

**MUST statements:**

- `atm-bd install` MUST record in `.atm-bd/installed.toml` the sha256 checksum of each file it writes into the repository.
- On each run, `atm-bd install` MUST print a warning naming the path of each locally changed file.
- When `.atm-bd/<profile>/<profile>.toml` sets an `implementation` value, `atm-bd install` MUST report that value as an override.

**MUST NOT statements:**

- `atm-bd install` MUST NOT replace a locally changed file unless it is given `--overwrite`.

### Rationale

Rand Lee, 19 Dec 2026: "Any local override/change w/ respect to the default must be warned when installing upgraded version." and "if it would be overwritten, there should be an --overwrite flag used." The checksum is how install tells a locally changed file from one it wrote. Warning on every run keeps a patch visible until the consumer files it upstream and the fixed release is installed with `--overwrite`. The `implementation` value is the registration point of REQ-ABD-0061, so it is reported as an override rather than treated as a change.

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd install <profile>` into a fresh repository, `.atm-bd/installed.toml` holds, in the profile's `sha256` table, one entry for each file install wrote, mapping its repository-relative path to the sha256 of its content.
- [ ] For a run of `atm-bd install <profile>`, each formula or template file it writes under `.atm-bd/` has a checksum entry in `.atm-bd/installed.toml`.
- [ ] Rerun `atm-bd install <profile>` with no file changed and observe no local-change warning.
- [ ] Change one installed file, rerun `atm-bd install <profile>` without `--overwrite`, and observe a warning naming that file's path and that the file content is unchanged; rerun again and observe the same warning.
- [ ] Rerun `atm-bd install <profile> --overwrite` and observe that the changed file is replaced by the package copy; rerun without `--overwrite` and observe no warning for it.
- [ ] Given `.atm-bd/example/example.toml` with `implementation = "example_override:ExampleProfile"`, `atm-bd install example` reports `example_override:ExampleProfile` as an override and leaves `example.toml` unchanged.

### Dependencies

**Related:**

- ADR-ABD-0012
- ADR-ABD-0006
- REQ-ABD-0024
- REQ-ABD-0026
- REQ-ABD-0061
- REQ-ABD-0069
- REQ-ABD-0074