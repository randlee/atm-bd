"""Assignment metadata crosses the cache, typed action and ATM template boundary."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

from atm_bd import bead
from atm_bd.beads import Cache
from atm_bd.cron_execute import _assignment_action
from atm_bd_types import Assign, AssignVars, Stage, Status

SHA = "0123456789abcdef0123456789abcdef01234567"


class NativeCache:
    def __init__(self, row: dict) -> None:
        self.row = row

    def list(self, _phase: str) -> dict:
        return {"rows": [{"bead": self.row, "blocked": []}]}


def cache_row() -> dict:
    return {
        "id": "task-1",
        "title": "task",
        "status": "open",
        "priority": 1,
        "labels": ["stage:dev"],
        "metadata": {"worktree": "/tmp/task-1", "base_commit": SHA},
    }


def test_cached_bead_reads_worktree_and_poured_base_commit() -> None:
    result = Cache("lite", NativeCache(cache_row())).list()
    assert isinstance(result, list)
    [cached] = result
    assert cached.worktree == "/tmp/task-1"
    assert cached.base_commit == SHA


def test_rust_backed_bead_cache_exposes_worktree_and_base_commit(monkeypatch) -> None:
    binding = SimpleNamespace(cache_module=SimpleNamespace(CacheError=type("CacheError", (Exception,), {})))
    monkeypatch.setitem(sys.modules, "atm_bd.store._cache_binding", binding)
    import atm_bd.store

    path = Path(atm_bd.store.__file__).with_name("cache.py")
    spec = importlib.util.spec_from_file_location("atm_bd.store._test_cache", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    CacheStore = module.CacheStore

    row = cache_row()
    view = {"bead": row, "blocked": []}
    result = CacheStore(None, "lite")._convert(view, {})
    assert result.worktree == "/tmp/task-1"
    assert result.base_commit == SHA


def test_assignment_template_source_has_phase_lead_and_bead_values(tmp_path: Path) -> None:
    template = tmp_path / "dev.xml.j2"
    template.write_text("{{ phase_lead }} {{ worktree_path }} {{ base_commit }}", encoding="utf-8")
    action = Assign(
        "assign:task-1",
        "dev",
        "task-1",
        "dev.xml.j2",
        AssignVars("task-1", "lite", "lite", None, "/tmp/task-1", SHA),
    )

    wire = _assignment_action(action, tmp_path, tmp_path, "phase-lead", "team")
    source = wire["request"]["message_source"]["Template"]
    assert source["var_file_values"] == {
        "task_id": "task-1",
        "phase": "lite",
        "profile": "lite",
        "phase_lead": "phase-lead",
        "worktree_path": "/tmp/task-1",
        "base_commit": SHA,
        "provider": {
            "create": "gh pr create --base '{base}' --head '{head}' --title '{title}' --body-file '{body_file}'"
        },
    }


def test_lite_templates_require_and_forward_assignment_metadata() -> None:
    root = Path(__file__).resolve().parents[4] / "plugins" / "atm-bd-lite" / "templates"
    dev = (root / "dev.xml.j2").read_text(encoding="utf-8")
    qa = (root / "qa.xml.j2").read_text(encoding="utf-8")
    assert "required_variables: [provider, task_id, phase, profile, phase_lead, worktree_path, base_commit]" in dev
    assert "WORKTREE='{{ worktree_path | string | cdata_escape }}'" in dev
    assert "BASE_COMMIT='{{ base_commit | string | cdata_escape }}'" in dev
    assert 'worktree add -b "$BRANCH" "$WORKTREE" "$BASE_COMMIT"' in dev
    assert '--arg worktree "$WORKTREE" --arg base_commit "$BASE_COMMIT"' in qa
    assert "worktree:$worktree,base_commit:$base_commit" in qa


def test_python_bead_factory_keeps_new_metadata_optional() -> None:
    row = bead("legacy", Status.OPEN, Stage.DEV)
    assert row.worktree is None and row.base_commit is None
