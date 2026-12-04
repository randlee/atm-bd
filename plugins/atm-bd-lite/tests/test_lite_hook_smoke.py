"""In-process entry-point smokes with controlled request and store fakes."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from atm_bd_types import HookReply, Stage, Status
from atm_bd_types._native import _bead

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "plugins/atm-bd-lite/scripts"


class FakeRequest:
    task_id = "non-lite-task"

    def is_phase_task(self) -> bool:
        return False


class FakeStore:
    def show(self, _bead_id: str):
        return _bead("non-lite-task", Status.OPEN, Stage.OTHER)


def load_script(name: str):
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    path = SCRIPTS / name
    spec = importlib.util.spec_from_file_location(
        f"lite_smoke_{name.replace('-', '_')}", path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "script",
    [
        "atm-bd-task-assign-hook.py",
        "atm-bd-task-start-hook.py",
    ],
)
def test_hooks_run_in_process_for_non_lite_stage(script: str) -> None:
    module = load_script(script)
    reply = module.hook(FakeRequest(), FakeStore(), None)
    assert isinstance(reply, HookReply)
    assert "not-applicable" in reply.to_json(None)


def test_cron_decider_imports_with_the_local_types_crate() -> None:
    assert callable(load_script("atm-bd-cron.py").decide)


def test_qa_finding_template_keeps_nonblocking_findings_out_of_dependency_graph() -> None:
    template = (
        ROOT / "plugins/atm-bd-lite/templates/qa.xml.j2"
    ).read_text(encoding="utf-8")

    assert '--parent "$ROOT"' in template
    assert '"phase-$PHASE,stage:finding"' in template
    assert '"phase-$PHASE,stage:fix"' not in template
    assert 'if [ "$BLOCKING" = true ]; then' in template
    assert 'bd dep add "$SPRINT" --blocked-by "$ID"' in template
    assert 'bd dep add "$ROOT"' not in template


def test_land_template_blocks_on_all_open_phase_findings() -> None:
    template = (
        ROOT / "plugins/atm-bd-lite/templates/land.xml.j2"
    ).read_text(encoding="utf-8")

    assert 'jq -er \'.metadata.phase_bead\'' in template
    assert 'bd list --parent "$ROOT"' in template
    assert '--status open,in_progress,blocked,deferred' in template
    assert '--label-any stage:finding --json' in template
    assert 'bd dep add "$TASK_ID" --blocked-by "$FINDING"' in template
    assert 'bd dep list "$TASK_ID" --type blocks --json' in template
    assert 'from the last sprint' in template
