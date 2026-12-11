# Profile installation hooks

Profile packages declare their own version in `assets/profile.toml`. `PhaseProfile.install(ctx)` returns a list of agent instruction blocks; it no longer returns ATM commands. `upgrade(ctx, *, from_version, to_version)` has the same return type. The `CoreProfile` default delegates upgrade to install. Existing profiles without an upgrade method also fall back to install.

`atm-bd install` compares the recorded profile version with the incoming version before invoking either hook. It calls upgrade only for a known increase in major version. A first install or a same-major update calls install. An existing unversioned install calls install and records a new baseline; invalid versions and major downgrades are refused with a remedy. The profile version is recorded only after the selected hook succeeds. Instruction blocks are printed in order after the record is updated, separated by blank lines; they are not executed.
