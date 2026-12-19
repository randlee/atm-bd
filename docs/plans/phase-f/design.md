# Phase f design: queues is a profile method with a core default

All references are at `76eb9db6`.

## Today

- `console` follows the profile pattern.
  - It has a core default, `CoreProfile.console` (`profile.py:235`), which prints `console: not implemented for <profile>` and returns 1.
  - The CLI calls the loaded profile (`cli.py` `console()`, `loaded.profile.console(loaded.context)`).
  - The Rust trait has a default for it (`plugin.rs` `fn console -> i32 { 1 }`).
  - The Python protocol `PhaseProfile` declares it (`atm_bd_types/__init__.py:98-109`, `stubs/atm_bd_types.pyi`, `src/python/stub.rs`).
- `queues` bypasses the profile.
  - `cli.py`'s `queues` branch imports `atm_bd.orchestration.queues` as `baseline`, builds the copied parser, and calls `baseline.main(args, repo_root=_repo(None))`.
  - `CoreProfile` has no `queues` method, and neither do the protocol, the stubs or the Rust trait. No profile can override it.
- The records disagree with each other.
  - REQ-ABD-0036 lists `queues(ctx) -> Queues` as a profile method with a core default (:23, :36, :39), and has no supersession note.
  - ADR-ABD-0011 (:39) and REQ-ABD-0090 (:17) make queues the copied orchestration command, with no override.
  - REQ-ABD-0039 (:15) marks its queues statements superseded, but :54 still says "`queues` returns five empty lists".
  - REQ-ABD-0036's "exactly eight methods, and no other" (:1, :11, :36-37) matches neither the protocol (10 members) nor the Rust trait (7 methods).
  - `docs/atm-bd/adr/ADR-ABD-0001.md:52` and the `cli.py:2` comment repeat the stale eight-method list.

## Design

1. **Profile method.** `queues(self, ctx: PhaseContext) -> int` is a profile method like `console`.
   - It returns the exit status.
   - It reads its options from `ctx.argv`.
   - It uses `ctx.main_repo` as the primary checkout (ADR-ABD-0001).
2. **Core default.** `CoreProfile.queues` is the copied command, moved unchanged from `cli.py`.
   - The import of `atm_bd.orchestration.queues` moves here.
   - So does the parser: `--phase` or `--root`, `--all`, `--stack`, `--json`, `--min-age`, `--state-file`.
   - It parses `["--phase", ctx.config.phase, *ctx.argv]` and returns `baseline.main(args, repo_root=ctx.main_repo)`.
   - `atm_bd/orchestration/` is not touched, so ADR-ABD-0011's copy and its three divergences stand.
3. **Dispatch.** `cli.py` gets `def queues(phase_name, *, cwd=None, argv=()) -> int`, shaped exactly like `console()`: `loaded = _load(phase_name, cwd, argv)`, then `return int(loaded.profile.queues(loaded.context))`. The `queues` branch in `main` calls it with `rest`.
4. **Protocol and trait.** Add `queues` beside `console`:
   - the Python protocol: `atm_bd_types/__init__.py`, `stubs/atm_bd_types.pyi`, the generated stub in `src/python/stub.rs`;
   - the Rust trait (`plugin.rs`): `fn queues(&self, _ctx: &PhaseContext) -> i32 { 0 }`, documented as "`atm-bd queues --phase <x>`: the exit status. The Python core default is the copied queues report (ADR-ABD-0011)."
5. **Tests.**
   - `test_cli.py`: `StubProfile` gains `queues`, and the dispatch table gets the `queues` row.
   - A new test: a profile subclass whose `queues` returns a sentinel value is the one called.
   - A new test: with `CoreProfile`, `atm-bd queues --phase <x>` calls `baseline.main` with `repo_root == ctx.main_repo` and the parsed options.
   - Each new test carries `@pytest.mark.records("REQ-ABD-0036", "ADR-ABD-0011")`.
   - `test_orchestration_queues.py` is unchanged.

Not changed:
- the queues output;
- `atm_bd/orchestration/`;
- the folder name, which ADR-ABD-0011 fixes;
- `--root`, which stays unreachable from the CLI as it is today.

## Record changes (on this planning branch, before dispatch)

- **ADR-ABD-0011.** The Decision says the copied command is the core default of the profile `queues` method, and a profile may override it as it may `console`. "Any other change is out of scope" applies to the copied module.
- **REQ-ABD-0036.**
  - The `queues` signature becomes `queues(ctx) -> int`.
  - The method list becomes the real one, as the protocol and the code have it: `hook_adapters`, `install`, `upgrade`, `start`, `stop`, `cancel`, `validate`, `cron`, `queues`, `console`, `session_context`.
  - The Rust trait is noted as carrying the subset it dispatches.
  - "Eight" and "no other method" are dropped.
  - New acceptance criterion: with a profile that overrides no `queues`, `atm-bd queues --phase <x>` prints the REQ-ABD-0090 report.
- **REQ-ABD-0090.** Unchanged: it covers the report's output. Which method produces it is REQ-ABD-0036's acceptance criterion.
- **REQ-ABD-0039.** Delete ":54 `queues` returns five empty lists".
- **ADR-ABD-0001:52.** Match REQ-ABD-0036 as amended. The sprint updates the `cli.py:2` comment to match.

Estimated production lines: about +12 net (a method of about 15 lines and a function of 3, minus the 14-line branch, plus 2 lines of protocol and trait). The cap is set to the measured count.
