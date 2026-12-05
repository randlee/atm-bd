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
    assert phase.lead == "alice"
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
