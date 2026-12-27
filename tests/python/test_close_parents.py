"""Parent closure derives decisions from one phase list and isolates failures."""

import pytest
from atm_bd import cron_collect
from atm_bd.bd import BdError


def parent(ident, **values):
    return {"id": ident, "issue_type": "molecule", "assignee": "", "status": "open", **values}


@pytest.fixture
def close(monkeypatch, tmp_path):
    (tmp_path / "profile.toml").write_text('close_types = ["molecule", "task"]\n')
    calls = []
    failures = set()

    class FakeBd:
        def __init__(self, cwd, *, deadline=None):
            self.deadline = deadline

        def close(self, ident):
            calls.append((ident, self.deadline))
            if ident in failures:
                raise BdError(f"controlled close failure: {ident}")

    monkeypatch.setattr(cron_collect, "Bd", FakeBd)
    return (
        lambda rows, cleared=(): cron_collect.close_parents(rows, tmp_path, deadline=15, cleared=cleared),
        calls,
        failures,
    )


@pytest.mark.parametrize(
    "changes,child_status,expected",
    [
        ({}, "closed", ["parent"]),
        ({"issue_type": "epic"}, "closed", []),
        ({"assignee": "dev"}, "closed", []),
        ({}, "open", []),
    ],
)
def test_parent_eligibility(close, changes, child_status, expected):
    run, calls, _ = close
    rows = [parent("parent", **changes), parent("child", parent="parent", status=child_status)]
    closed, errors = run(rows)
    assert closed == expected and not errors
    assert calls == [(ident, 15) for ident in expected]


def test_nested_parents_close_bottom_up(close):
    run, calls, _ = close
    rows = [parent("a"), parent("b", parent="a"), parent("c", parent="b", status="closed")]
    assert run(rows) == (["b", "a"], [])
    assert calls == [("b", 15), ("a", 15)]


@pytest.mark.parametrize("blocker_status", [None, "open", "closed"])
@pytest.mark.records("REQ-ABD-0099")
def test_parent_blockers_are_resolved_only_from_phase_list(close, blocker_status):
    run, calls, _ = close
    rows = [
        parent("p", dependencies=[{"type": "blocks", "depends_on_id": "blocker"}]),
        parent("c", parent="p", status="closed"),
    ]
    if blocker_status is not None:
        rows.append(parent("blocker", status=blocker_status))
    closed, errors = run(rows)
    assert closed == (["p"] if blocker_status == "closed" else [])
    assert len(calls) == len(closed) and not errors


@pytest.mark.records("REQ-ABD-0092")
def test_parent_can_close_when_external_blocker_is_cleared(close):
    run, _, _ = close
    rows = [
        parent("p", dependencies=[{"type": "blocks", "depends_on_id": "outside"}]),
        parent("c", parent="p", status="closed"),
    ]
    assert run(rows, ["outside"]) == (["p"], [])


def test_failed_parent_is_reported_and_other_parent_still_closes(close):
    run, calls, failures = close
    failures.add("a")
    rows = [
        parent("a"),
        parent("a.1", parent="a", status="closed"),
        parent("b"),
        parent("b.1", parent="b", status="closed"),
    ]
    closed, errors = run(rows)
    assert closed == ["b"] and calls == [("a", 15), ("b", 15)]
    assert len(errors) == 1 and "controlled close failure: a" in errors[0]["body"]
