"""Exercise the copied lite store boundaries with controlled cache rows."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cli, refresh
from atm_bd_types import ErrorId, Refusal
from atm_bd_types._stores import PhaseFilesCli


def test_phase_loader_reads_shared_phase_lead_and_plugin_root(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    path = tmp_path / ".atm-bd/phase-lite.toml"
    path.write_text(
        'phase = "lite"\nteam = "team"\nphase-lead = "alice"\n[plugin]\nprofile = "atm-bd-lite"\nroot = "root-1"\n',
        encoding="utf-8",
    )
    phase = PhaseFilesCli().load(str(path), "lite")
    assert not isinstance(phase, Refusal)
    assert phase.phase_lead == "alice"
    assert phase.key("root") == "root-1"


def test_phase_loader_reads_only_top_level_integration_branch(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    path = tmp_path / ".atm-bd/phase-lite.toml"
    head = 'phase = "lite"\nteam = "team"\nphase-lead = "alice"\n'
    plugin = '[plugin]\nprofile = "atm-bd-lite"\nroot = "root-1"\nrepo = "owner/repo"\nintegration_branch = "ignored"\n'
    path.write_text(head + 'integration_branch = "develop"\n' + plugin)
    phase = PhaseFilesCli().load(str(path), "lite")
    assert not isinstance(phase, Refusal)
    assert phase.key("integration_branch") == "develop"
    assert phase.key("root") == "root-1" and phase.key("repo") == "owner/repo"
    path.write_text(head + plugin)
    phase = PhaseFilesCli().load(str(path), "lite")
    assert not isinstance(phase, Refusal) and phase.key("integration_branch") is None
    for value in ('""', '"   "', "1"):
        path.write_text(head + f"integration_branch = {value}\n" + plugin)
        refusal = PhaseFilesCli().load(str(path), "lite")
        assert isinstance(refusal, Refusal) and refusal.id == ErrorId.PHASE_CONFIG_INVALID
        assert "integration_branch" in refusal.message() and "then retry" in refusal.message()


def test_unknown_blockers_refuse_instead_of_treating_bead_as_ready(monkeypatch) -> None:
    binding = SimpleNamespace(cache_module=SimpleNamespace(CacheError=type("CacheError", (Exception,), {})))
    monkeypatch.setitem(sys.modules, "atm_bd.store._cache_binding", binding)
    import atm_bd.store

    path = Path(atm_bd.store.__file__).with_name("cache.py")
    spec = importlib.util.spec_from_file_location("atm_bd.store._test_cache", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    CacheStore = module.CacheStore

    row = {"id": "tst-1", "status": "open", "labels": ["stage:dev"], "metadata": {}, "dependencies": []}
    view = {"bead": row, "blocked": None}
    cache = SimpleNamespace(get=lambda _id: {"row": view}, list=lambda _phase: {"rows": [view]})
    result = CacheStore(cache, "lite").show("tst-1")
    assert isinstance(result, Refusal)
    assert result.id == ErrorId.CACHE_UNAVAILABLE
    assert "unknown" in repr(result)
    view["blocked"] = []
    ready = CacheStore(cache, "lite").show("tst-1")
    assert not isinstance(ready, Refusal)
    assert ready.open_blockers == []


def test_missing_cache_wheel_refusal_explains_local_install(monkeypatch) -> None:
    import builtins

    from atm_bd_types import Hook
    from atm_bd_types._stores import CacheStore

    original = builtins.__import__

    def without_cache(name, *args, **kwargs):
        if name == "atm_bd.store.cache":
            raise ModuleNotFoundError("bd_cache_rs missing", name="bd_cache_rs")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_cache)
    refusal = CacheStore.for_phase("lite")
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.CACHE_UNAVAILABLE
    message = refusal.message(Hook.TASK_ASSIGN)
    assert "bd-cache-rs 0.2.0 wheel" in message
    assert "not on PyPI" in message and "then retry" in message


def test_cron_journal_collects_escalations_without_acknowledging() -> None:
    from atm_bd.cron import journal_tick

    events = []
    item = {"seq": 9, "phase": "lite", "bead": "tst-1", "last_error": "BD_CACHE.PRECONDITION: changed"}
    store = SimpleNamespace(
        drain=lambda: events.append(("drain",)) or [item],
        cache=SimpleNamespace(
            sync=lambda phase, timeout: events.append(("sync", phase, timeout)) or {"deferred": False},
            list=lambda phase: {"rows": [], "outage": None},
        ),
    )
    result = journal_tick("lite", store)
    assert result.escalations == [item]
    assert result.deferred is False
    assert events == [("drain",), ("sync", "lite", 4)]


@pytest.mark.parametrize(
    ("report", "rows", "expected_fresh", "read_rows"),
    [
        ({"deferred": True, "outage": None}, [], False, False),
        (
            {"deferred": False, "outage": None},
            [{"bead": {"id": "tst-root", "status": "open", "priority": 1}, "blocked": None}],
            False,
            True,
        ),
        (
            {"deferred": False, "outage": None},
            [{"bead": {"id": "tst-1", "status": "open", "priority": 2}, "blocked": []}],
            True,
            True,
        ),
    ],
)
def test_refresh_returns_whether_the_cache_has_a_decision_safe_snapshot(
    report, rows, expected_fresh, read_rows
) -> None:
    calls = []

    def list_rows(phase):
        calls.append(("list", phase))
        return {"rows": rows, "outage": None}

    cache = SimpleNamespace(
        sync=lambda phase, timeout: calls.append(("sync", phase, timeout)) or report,
        list=list_rows,
    )

    assert refresh(cache, "lite", 12.5) is expected_fresh
    assert calls[0] == ("sync", "lite", 12.5)
    assert (len(calls) == 2) is read_rows


def test_refresh_preserves_outage_as_typed_refusal() -> None:
    cache = SimpleNamespace(
        sync=lambda *_: {"deferred": False, "outage": {"last_error": "BD_CACHE.BD_UNAVAILABLE: auth failed"}},
        list=lambda *_: pytest.fail("an outage must not read cached rows"),
    )
    refusal = refresh(cache, "lite")
    assert isinstance(refusal, Refusal)
    assert refusal.message() == ("CACHE_UNAVAILABLE: phase=lite, reason=BD_CACHE.BD_UNAVAILABLE: auth failed")


def test_cron_runner_drains_before_collect_decide_and_execute(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron

    calls = []
    phase_file = SimpleNamespace(key={"team": "team", "profile": "atm-bd-lite"}.get, phase_lead="lead")
    cache = SimpleNamespace(
        sync=lambda phase, timeout: calls.append(("sync", phase, timeout)) or {"deferred": False},
        list=lambda phase: {"rows": [], "outage": None},
        close=lambda: calls.append(("close",)),
    )
    store = SimpleNamespace(cache=cache, drain=lambda: calls.append(("drain",)) or [])
    fake = SimpleNamespace(CacheStore=SimpleNamespace(for_phase=lambda phase: store))
    monkeypatch.setitem(sys.modules, "atm_bd.store.cache", fake)
    monkeypatch.setattr(cron, "_phase_context", lambda _repo, _phase: phase_file)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    monkeypatch.setitem(
        sys.modules,
        "atm_bd.cron_collect",
        SimpleNamespace(
            collect=lambda *_: calls.append(("collect",)) or "facts",
            load_params=lambda *_: "params",
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "atm_bd.cron_execute",
        SimpleNamespace(
            execute=lambda *_: calls.append(("execute",)) or [],
            acknowledge_outputs=lambda *_: None,
            _read_keys=lambda *_: set(),
            _write_json=lambda *_: None,
        ),
    )

    def decide(facts, params):
        calls.append(("decide", facts, params))
        return []

    assert cron.handle_cron(
        {"hook": "cron.tick", "phase": "lite", "caller": {"identity": "lead"}}, tmp_path, decide
    ) == {"result": "pass-through"}
    assert calls == [
        ("drain",),
        ("sync", "lite", 4),
        ("collect",),
        ("close",),
        ("decide", "facts", "params"),
        ("execute",),
    ]


def test_lite_store_drains_with_core_budgets_and_filters_phase(monkeypatch) -> None:
    binding = SimpleNamespace(cache_module=SimpleNamespace(CacheError=type("CacheError", (Exception,), {})))
    monkeypatch.setitem(sys.modules, "atm_bd.store._cache_binding", binding)
    import atm_bd.store

    spec = importlib.util.spec_from_file_location(
        "atm_bd.store._test_drain", Path(atm_bd.store.__file__).with_name("cache.py")
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls = []
    rows = [{"phase": "lite", "seq": 1}, {"phase": "other", "seq": 2}]
    native = SimpleNamespace(
        drain=lambda start, hard: calls.append((start, hard)),
        unannounced_escalations=lambda: rows,
        mark_announced=lambda seq: calls.append(("mark", seq)),
    )
    store = module.CacheStore(native, "lite")
    assert store.drain() == [rows[0]]
    store.mark_announced(1)
    assert calls == [(20, 25), ("mark", 1)]


def _other_profile(root: Path, manifest: str) -> Path:
    skill = root / ".claude/skills/other-profile"
    (skill / "templates").mkdir(parents=True)
    (skill / "profile.toml").write_text(manifest)
    (skill / "templates/refuse.md.j2").write_text("no")
    path = root / ".atm-bd/phase-o.toml"
    path.parent.mkdir()
    path.write_text('phase = "o"\nteam = "team"\nphase-lead = "alice"\n[plugin]\nprofile = "other-profile"\n')
    return path


def test_a_hook_loads_the_profile_the_phase_file_names_with_only_its_own_templates(tmp_path: Path) -> None:
    from atm_bd_types import Template

    path = _other_profile(tmp_path, 'name = "other"\n[templates]\nrefuse = "templates/refuse.md.j2"\n')
    phase = PhaseFilesCli().load(str(path), "other")
    assert not isinstance(phase, Refusal)
    assert phase.profile == "other" and phase.key("profile") == "other-profile"
    assert phase.template(Template.REFUSE).endswith(".claude/skills/other-profile/templates/refuse.md.j2")
    lite = PhaseFilesCli().load(str(path), "lite")
    assert isinstance(lite, Refusal) and lite.id == ErrorId.PROFILE_MISMATCH
    assert "profile=other-profile," in lite.message() and "expected=lite" in lite.message()
    assert "set [plugin] profile to the lite profile, then retry" in lite.message()


def test_a_template_the_manifest_names_but_is_missing_is_refused_with_its_path(tmp_path: Path) -> None:
    path = _other_profile(tmp_path, 'name = "other"\n[templates]\nqa-pass = "templates/gone.md.j2"\n')
    refusal = PhaseFilesCli().load(str(path), "other")
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.PHASE_UNREADABLE
    assert "templates/gone.md.j2" in refusal.message() and "then retry" in refusal.message()


def test_an_unknown_or_uninstalled_profile_is_a_profile_mismatch(tmp_path: Path) -> None:
    path = _other_profile(tmp_path, 'name = "other"\n')
    for name in ("not-installed", "../other-profile"):
        path.write_text(f'phase = "o"\nteam = "team"\nphase-lead = "alice"\n[plugin]\nprofile = "{name}"\n')
        refusal = PhaseFilesCli().load(str(path), "other")
        assert isinstance(refusal, Refusal) and refusal.id == ErrorId.PROFILE_MISMATCH
        assert f"profile={name}" in refusal.message() and f"run atm-bd install {name}, then retry" in refusal.message()


def test_the_tick_uses_the_skill_folder_of_the_phase_files_profile(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron

    _other_profile(tmp_path, 'name = "other"\n')
    seen = []
    cache = SimpleNamespace(
        sync=lambda *_: {"deferred": False}, list=lambda _: {"rows": [], "outage": None}, close=lambda: None
    )
    store = SimpleNamespace(cache=cache, drain=list)
    fake = SimpleNamespace(CacheStore=SimpleNamespace(for_phase=lambda phase: store))
    monkeypatch.setitem(sys.modules, "atm_bd.store.cache", fake)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"alice": "lead"})
    collect = SimpleNamespace(collect=lambda *_: "facts", load_params=lambda skill: seen.append(skill) or "params")
    monkeypatch.setitem(sys.modules, "atm_bd.cron_collect", collect)
    execute = SimpleNamespace(
        execute=lambda _actions, _repo, skill, *_: seen.append(skill) or [],
        acknowledge_outputs=lambda *_: None,
        _read_keys=lambda *_: set(),
        _write_json=lambda *_: None,
    )
    monkeypatch.setitem(sys.modules, "atm_bd.cron_execute", execute)
    envelope = {"hook": "cron.tick", "phase": "o", "caller": {"identity": "alice"}}
    assert cron.handle_cron(envelope, tmp_path, lambda *_: []) == {"result": "pass-through"}
    assert seen == [tmp_path / ".claude/skills/other-profile"] * 2


def test_the_tick_refuses_an_unreadable_phase_file_without_naming_a_profile(tmp_path: Path) -> None:
    refusal = PhaseFilesCli().load(str(tmp_path / "missing.toml"), None)
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.PHASE_UNREADABLE
