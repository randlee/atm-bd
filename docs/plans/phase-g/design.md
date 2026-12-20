# Phase g: behaviour-neutral repository layout

Release: 0.26.0 (Rand 2026-12-19).

Request (Rand 2026-12-19): refactor the code layout with no behaviour change, based on the completed phase e and phase f.1 work. Base: integrate/phase-g @ 7c364e54 (phase e top f6b1361f + phase-f.1 5080ec68).

## Rule

A refactor changes structure only. Every sprint proves no behaviour change:

1. Tests, with `ATM_TEST_BD` unset and `ATM_TEST_ATM=$(command -v atm)`, run as `uv run --frozen --no-sync pytest -q --ignore=tests/python/test_pyright.py <core> <lite>`. The core suite collects 568 tests (567 passed, 1 skipped) and the lite suite 190 (187 passed, 3 skipped), as at 5080ec68.
2. The wheel and the sdist. The built wheel's file list and per-file sha256 (excluding the `.so`, `RECORD`, and the SBOM's serialNumber and timestamp) equal the baseline wheel built at 7c364e54 with ci.yml:33's command. Then build the sdist with the changed release command (prerelease-archive.yml:256), build a wheel from that sdist, and compare it to the same baseline.
6. Ruff: `ruff check python tests` and `ruff format --check python tests` (stubs/ and tests/fixtures excluded, line length 120) are clean. Every existing format step in ci.yml still covers exactly the files it covers today; no file is reformatted.
3. `cargo test -p atm-bd-types` passes, and the line_budget total is unchanged at 8,394.
4. `atm-bd install atm-bd-lite` in this repository gives no diff under `.claude`, `.codex`, `.cursor` or `.atm-bd`.
5. No fix and no deletion rides along, beyond the `build.rs` replacement in g-2.

## Target layout

- `python/atm_bd/`: shared core.
- `python/atm_bd_types/`: the pyo3 shim.
- `python/atm_bd_lite/`: the lite profile, Python and wheel assets.
- `tests/`: core tests.
- `stubs/`: type stubs.
- `crates/atm-bd-types/`: Rust only (pyo3 behind the `python` feature).
- `plugins/atm-bd-lite/`: lite tests and the `.d2` diagram sources only (not in the wheel).
- `pyproject.toml`, `uv.lock` and `.python-version`: at the repository root, with `[tool.maturin] manifest-path = "crates/atm-bd-types/Cargo.toml"`.
- One wheel (ADR-ABD-0002).

## Pinned names (do not move)

Consumers' installed files name these by dotted name or path, so moving them is a visible change:
- `site_build` and `plan_graph` (hexide-bd imports them, #577).
- `route_hook` and everything it imports: `phase`, `plugins`, `profile`, `routes`, `models`. Its bytes are part of the launcher hash (profile.py:243-245).
- `skills/atm-beads/scripts/profile-python.py`
- `bd`, `models`, `venvs`, `phase`, `nag`, `cron_errors`, `cron_collect`, `phase_report`, `phase_report_layout`, `atm`
- `qa/`, `__main__`, `cli`
- `orchestration/` (ADR-ABD-0011 fixes the folder name)

## Sprints

### g-1: root move (first, alone)
- `crates/atm-bd-types/{pyproject.toml,uv.lock,.python-version,pyrightconfig.json}` → the repo root
- `crates/atm-bd-types/stubs/` → `stubs/`
- `crates/atm-bd-types/python/{atm_bd,atm_bd_types,atm_bd_lite}/**` → `python/…`, same relative paths
- `crates/atm-bd-types/tests/{python,fixtures,pyright}/**` → `tests/{python,fixtures,pyright}/**`

Edits:
- pyproject `readme = "README.md"`, `manifest-path`, cache-keys, `lite-source` path.
- No root `[tool.ruff]`: it would reformat 69 files under `scripts/`, `plugins/` and `.github/scripts`. Put the existing Ruff settings in `python/ruff.toml` and `tests/ruff.toml` instead, so every file formats exactly as today.
- Suppress the LICENSE file that maturin adds at the root (`license-files = []`, or whatever keeps the wheel file list identical). If it can't be suppressed, report it with the measured diff and don't ship.
- Test path fixes: conftest.py:11/106, test_stubs.py:14/24, the `parents[4]` → `parents[2]` sites (test_bd_scope:9, test_cli:357/619, test_exported_schemas:8/13/24, test_hook_check_specs:12, test_instructions:175/358, test_phase_report:10, test_routes:115/208/349), test_profile_python, plugins/atm-bd-lite/tests/test_lite_routes.py:18 and test_lite_hook_smoke.py:18 (route_double path), test_atm_template_validation.py:14, test_qa_kit_findings.py:224, atm_bd_lite/__init__.py:37.
- Line numbers below are hints. Derive the full list with `git grep -n "crates/atm-bd-types"`, and classify each hit as a moved Python path (edit) or the Rust crate path (keep). Also list every `uv run` and `uv sync` without `--project` that now resolves to the root pyproject.
- The sdist: prerelease-archive.yml:256, and the python-distribution `source`/`manifest` entries in release/publish-artifacts.toml (:30/47-50) and sc-publish-consumer-input.json (:23/35/43-46).
- ruff: ci.yml:191 runs `ruff check python tests` from the root (not `.`), with the existing extend-exclude (stubs, tests/fixtures) in the new config files.
- CI and scripts: ci.yml:33/118/133/174/188/191/193/196/197/202/210/214/275, pages.yml:8/33/37, release-preflight.yml:280, justfile:7/13-15, scripts/prerelease_tag.py:43-45/90 and its test, scripts/stubgen.py:4-5, release/publish-artifacts.toml:41/47/49, release/sc-publish-consumer-input.json:35/43/45, plugin.rs:300.
- Owned: everything above.

### g-2: lite wheel content into python/atm_bd_lite (after g-1)
Move `plugins/atm-bd-lite/{GRAPH.md,README.md,SKILL.md,policy.toml,profile.toml,formulas,resources,scripts,templates,diagrams/*.yaml}` to `python/atm_bd_lite/assets/skills/atm-bd-lite/`, and `roles.toml` and `roles/` to `python/atm_bd_lite/assets/`. This is the exact wheel layout. Track `python/atm_bd_lite/assets/profile.toml`, the 3 lines build.rs:72-74 writes. Delete `build.rs` and `lite-source`. `scripts/prerelease_tag.py` already bumps SKILL.md's version; it also bumps `assets/profile.toml`'s.

Edits:
- pyproject: delete the out-dir includes; exclude `__pycache__` and `*.d2`.
- conftest.py:105-121 registry → `python/atm_bd_lite/assets`.
- The core tests' lite paths: test_cli:358, test_instructions:176/358, test_phase_report:11, test_hook_check_specs:12, test_routes:115/208/349.
- Each lite test's `parents[1]` profile root (hook_support.py:8 and the 16 test files listed in the plan notes).
- ci.yml:275 root; Ruff exclude for the assets.
- scripts/gen_diagram_pages.py keeps reading `plugins/*/diagrams/*.d2`; the `.yaml` each `.d2` pairs with is now under assets.

Owned: `plugins/atm-bd-lite/**` (moved out), `python/atm_bd_lite/**`, `crates/atm-bd-types/build.rs`, `lite-source`, `plugin.rs`, conftest, the lite tests, prerelease_tag.py.

- Version: a deterministic test checks that the assets SKILL.md version and assets/profile.toml version equal the Cargo version; test_prerelease_tag_versions covers the new file. The tracked SKILL.md already ends in one LF with no CR, matching build.rs's join, so it is byte-identical.

### g-3: regroup unpinned core modules (after g-2)
- `compiler/` ← transaction_compiler, hook_check, hook_contract, compiler_templates/
- `plan/` ← plan_checks, plan_graph
- `reports/` ← site_build, release_reports

Edits:
- Imports at cli.py:27/35/453/629/648, profile.py:15/18, transaction_compiler (relative), release_reports.py:14.
- transaction_compiler.py:122 `route_hook` path → `.parent.parent`.
- pyproject include and exclude paths; ci.yml:202/210; pages.yml:8/37; check_release_reports.py:11; scripts/tests/test_build_site.py:9.
- Test imports.

Owned: `python/atm_bd/**` and every importer of a moved module, found by grep. These include plugins/atm-bd-lite/tests/test_hook_specs.py, test_lite_hook_smoke.py, route_double.py, test_transaction_compiler.py, test_hook_contract.py, test_plan_checks.py, test_site_build.py, test_verify_phase_end.py and .github/scripts/tests/test_check_release_reports.py. g-3 runs after g-2, so the two never share a file.

### g-4: record and doc path text (after g-3)
Path text only, in README.md, docs/architecture.md, hook-authoring.md, CODEOWNERS, and the records the plan notes list (ADR-ABD-0002:52/63, ADR-ABD-0003:305, ADR-ABD-0011:39, REQ-ABL-0004/0034-0045, REQ-ABD-0027/0031/0060/0085, REQ-ABT-0016/0023). Historical plans, `.sc/` and `site/` are untouched.

## Listed, not done (separate decision)
- dead `hook_protocol.py`
- `atm_bd/diagrams/router.*`
- `session_start/test_session_start_shared.py`, which never runs
- stale CODEOWNERS rows
- leftover `atm_bd_bootstrap.py` copies
- dev.xml.j2:73 calls `atm_bd.PR_CREATE_TEMPLATE`, which is undefined

## Review of owner-protected paths
g-1 to g-3 edit CODEOWNERS paths: .github/workflows, scripts/, the lite scripts, profile.toml, templates and diagrams. They are moves and path edits only. arch-ai reviews each PR, as for every non-sandbox merge. CODEOWNERS rows point at the old paths until g-4 updates them.
