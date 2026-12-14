# Requirement: The phase-file loader loads the profile that the phase file names

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-06  
**Last Updated:** 2026-12-15  
**Owner:** Rand Lee  

---

## REQ-ABD-0038: The phase-file loader loads the profile that the phase file names

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The phase-file loader MUST read the profile manifest `.claude/skills/<name>/profile.toml`, where `<name>` is the `[plugin]` `profile` value of the phase file.
- The phase-file loader MUST read only the template files that the profile manifest lists under `[templates]`.
- When the profile manifest lists a template whose file does not exist, the phase-file loader MUST return a `PHASE_UNREADABLE` refusal.
- The message of the missing-template refusal MUST contain the path of the missing file.
- The message of the missing-template refusal MUST contain the remedy `run atm-bd install <name>, then retry`.
- When the folder `.claude/skills/<name>` holds no `profile.toml`, the phase-file loader MUST return a `PROFILE_MISMATCH` refusal.
- The message of the uninstalled-profile refusal MUST contain the remedy `run atm-bd install <name>, then retry`.
- When a caller names a profile that differs from the `name` value of the profile manifest, the phase-file loader MUST return a `PROFILE_MISMATCH` refusal.
- The message of the wrong-caller refusal MUST contain `<name>`.
- The message of the wrong-caller refusal MUST contain the profile that the caller named.
- The message of the wrong-caller refusal MUST contain the remedy `set [plugin] profile to the <caller's profile> profile, then retry`.
- When a task-close hook asks for a template that the profile manifest does not list, `HookAction.close` MUST return a `PHASE_UNREADABLE` refusal.
- The message of the unlisted-template refusal MUST contain the remedy `add it under [templates], run atm-bd install, then retry`.
- The cron tick MUST read its policy from the one `policy.toml` that install writes under `.atm-bd/<name>/` or `.atm-bd/<profile-base>/`.
- The cron tick MUST read its assignment templates from the repository folder `.atm-bd/<name>/templates/` or `.atm-bd/<profile-base>/templates/`.

**MUST NOT statements:**

- `HookAction.close` MUST NOT return a `task.close` action whose template path is empty.

### Rationale

The phase file names its profile, and a profile's files live under its own skill folder with its `profile.toml`. A loader that reads only atm-bd-lite's folder makes every other profile's hooks and cron run lite's policy and templates. A profile lists the templates it uses, so the loader asks for no others. Each refusal names what is wrong and the command that fixes it, so the agent that reads it can act. Version 0.2.0 follows the G7 install layout: `policy.toml` has one copy under `.atm-bd/<profile>/` (or the profile-base directory), so cron no longer reads its policy from `.claude/skills/<name>`. Cron reads its assignment templates from the repository copies that install writes under `.atm-bd/<name>/templates/` (or the profile-base `templates/` folder), not from the profile wheel: ANC-140 keeps repository copies of templates until sc-compose's drop-in support has been tested after its release, ANC-056 places a profile's templates in `.atm-bd/<profile>/templates/`, and ANC-122 and ANC-123 call templates by a path relative to the repository root. Rand Lee ruled on 2026-12-15 at 00:36 PT: "we need to keep repo copies until sc-compose released and tested". Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361); consistent with REQ-ABD-0070 v0.2.0.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a phase file whose `[plugin]` `profile` is `other-profile` and a manifest `.claude/skills/other-profile/profile.toml` with `name = "other"` that lists only the `refuse` template, `PhaseFilesCli().load(path, "other")` returns a phase file whose `profile` is `other` and whose `refuse` template path is under `.claude/skills/other-profile`.
- [ ] With the same files, `PhaseFilesCli().load(path, "lite")` returns a refusal whose error id is `PROFILE_MISMATCH` and whose message contains `profile=other-profile`, `expected=lite` and `set [plugin] profile to the lite profile, then retry`.
- [ ] With a manifest that lists `qa-pass = "templates/gone.md.j2"` and no such file, the load returns a refusal whose error id is `PHASE_UNREADABLE` and whose message contains `templates/gone.md.j2` and `run atm-bd install other-profile, then retry`.
- [ ] With a phase file whose `[plugin]` `profile` is `not-installed`, the load returns a refusal whose error id is `PROFILE_MISMATCH` and whose message contains `run atm-bd install not-installed, then retry`.
- [ ] With a phase file whose `[plugin]` `profile` is `../other-profile`, the load returns a refusal whose error id is `PROFILE_MISMATCH`.
- [ ] With a phase file built with no `qa-pass` template, `HookAction.close(request, phase, phase.template(Template.QA_PASS), "blocked")` makes a reply whose result is `refused`, whose message contains `PHASE_UNREADABLE` and `add it under [templates], run atm-bd install, then retry`, and that holds no `task.close` action.
- [ ] One cron tick of a phase whose `[plugin]` `profile` is `other-profile` passes the `policy.toml` under `.atm-bd/other-profile/` to the policy loader and the repository folder `.atm-bd/other-profile/templates/` to the assignment executor, and the tick reads no template from the profile wheel.
- [ ] With an installed atm-bd-lite and a phase file whose `[plugin]` `profile` is `atm-bd-lite`, `PhaseFilesCli().load(path, "lite")` returns a phase file whose `profile` is `lite`.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABD-0031
- REQ-ABD-0070

### Implementation Notes

Source: ab-lead, 6 Dec 2026 (bead abd-1ua.81, ATM messages 01M94TX0VMFPGTBSVVK76VQGE2 and 01M94VNB1NSPFQT0R8S9GVGS2M), applying the locked extensibility design (Rand Lee, 5 Dec 2026 15:33 PT, phaseprofile-design.md): "The phase file names its profile and nothing more about code", and a profile is a package of files with its `profile.toml`. The native phase file holds five template slots; a template the manifest does not list is an empty slot, and the refusal in `HookAction.close` is what keeps an empty slot out of a `task.close` action. A caller that names no profile (the cron tick) accepts the profile the phase file names.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
