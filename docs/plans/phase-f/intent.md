# Phase f intent: atm-bd queues dispatches through the profile

## Request (Rand Lee, 19 Dec 2026, verbatim)

- "queues is atm-bd default impelementation of 'atm-bd queues' subcommand which other profiles can override. just like 'atm-bd console' which only atm-bd-orchestration supplies"
- "if there are any descrepencies in records or source, it is a problem that needs to be fixed"
- "no, I want it in a hotfix that we can deliver in < 15 minutes."

## Base

`integrate/phase-f` is cut from `76eb9db6`, the top of phase e's stack (`fix/e3-r2`, PR #557). Phase e changes the same queues lines in `cli.py`: it passes `repo_root=_repo(None)`. The phase PR targets `develop` after phase e lands.

## Consumer and reproduction

The consumers are profiles: atm-bd-lite, and any downstream profile that wants its own queues report. On `76eb9db6`, a profile that defines `queues` is never called, because `cli.py` imports `atm_bd.orchestration.queues` and calls it directly.

## Design (verified against records and code; see design.md)

The design was verified against the records and code, as `design.md` sets out. The copied orchestration command stays byte-identical as the core default of a `queues` profile method. The CLI calls `queues` through the profile, as it calls `console`.

## Scope

In scope:
- the profile `queues` method and its dispatch;
- the record text that contradicts it: ADR-ABD-0011, REQ-ABD-0036, REQ-ABD-0039 and REQ-ABD-0090;
- docs/architecture.md line 52.

Out of scope:
- any change inside `atm_bd/orchestration/`;
- the queues output;
- renaming the folder;
- any profile other than the core default.
