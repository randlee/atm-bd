from __future__ import annotations

from types import SimpleNamespace

from atm_bd import beads
from atm_bd_types import Refusal


def test_cache_reads_branch_from_metadata() -> None:
    row = {
        "id": "bo-3",
        "title": "dev task",
        "status": "open",
        "priority": 2,
        "labels": ["phase-bo", "stage:dev"],
        "assignee": "dev",
        "dependencies": [],
        "metadata": {
            "branch": "feature/work",
            "stack_bead": "bo-stack",
            "phase_bead": "root-1",
        },
    }
    cache = SimpleNamespace(list=lambda _phase: {"rows": [{"bead": row, "blocked": []}]})

    listed = beads.Cache("bo", cache).list()

    assert not isinstance(listed, Refusal)
    assert [(item.id, item.branch) for item in listed] == [("bo-3", "feature/work")]
