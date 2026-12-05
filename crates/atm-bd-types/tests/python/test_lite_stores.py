"""Exercise the copied lite store boundaries with controlled cache rows."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

from atm_bd import cli
from atm_bd_types import ErrorId, Refusal
from atm_bd_types._stores import PhaseFilesCli


def test_phase_loader_reads_shared_phase_lead_and_plugin_root(tmp_path: Path) -> None:
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    path = tmp_path / ".atm-bd/phase-lite.toml"
    path.write_text(
        'phase = "lite"\nteam = "team"\nphase-lead = "alice"\n'
        '[plugin]\nprofile = "atm_bd_lite:PhaseProfile"\nroot = "root-1"\n',
        encoding="utf-8",
    )
    phase = PhaseFilesCli().load(str(path), "lite")
    assert not isinstance(phase, Refusal)
    assert phase.phase_lead == "alice"
    assert phase.key("root") == "root-1"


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


def test_cron_journal_reports_before_acknowledging() -> None:
    from atm_bd.cron import journal_tick

    events = []
    item = {"seq": 9, "phase": "lite", "bead": "tst-1", "last_error": "BD_CACHE.PRECONDITION: changed"}

    class Store:
        cache = SimpleNamespace(sync=lambda phase, timeout: events.append(("sync", phase, timeout)))

        def drain(self):
            events.append(("drain", 20, 25))
            return [item]

        def mark_announced(self, seq):
            events.append(("mark", seq))

    def delivered(value):
        events.append(("report", value["seq"]))
        return True

    assert journal_tick("lite", Store(), delivered) is None
    assert events == [("drain", 20, 25), ("sync", "lite", 4), ("report", 9), ("mark", 9)]
    events.clear()
    refusal = journal_tick("lite", Store(), lambda _item: False)
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.CACHE_UNAVAILABLE
    assert events == [("drain", 20, 25), ("sync", "lite", 4)]


def test_cron_runner_drains_and_returns_stable_incomplete_error(monkeypatch, tmp_path: Path) -> None:
    from atm_bd.cron import handle_cron

    calls = []
    cache = SimpleNamespace(
        sync=lambda phase, timeout: calls.append(("sync", phase, timeout)),
        close=lambda: calls.append(("close",)),
    )
    store = SimpleNamespace(cache=cache, drain=lambda: calls.append(("drain",)) or [])
    fake = SimpleNamespace(CacheStore=SimpleNamespace(for_phase=lambda phase: store))
    monkeypatch.setitem(sys.modules, "atm_bd.store.cache", fake)
    envelope = {"hook": "cron.tick", "phase": "lite"}
    first = handle_cron(envelope, tmp_path)
    second = handle_cron(envelope, tmp_path)
    assert first == second
    assert first["result"] == "refused" and "CACHE_UNAVAILABLE" in first["message"]
    assert "collector and action executor" in first["message"]
    assert "atm cron end --phase lite" in first["message"]
    assert calls == [("drain",), ("sync", "lite", 4), ("close",)] * 2
    assert handle_cron({"hook": "cron.stop", "phase": "lite"}, tmp_path) == {"stop": False}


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
