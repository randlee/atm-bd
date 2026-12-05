"""REQ-ABD-0031 close passes use controlled cache rows only."""

from atm_bd.beads import CachedBead
from atm_bd.cron import assign_pass, close_snapshot
from atm_bd_types import Assign, AssignVars, Stage, Status


def bead(bid, *, parent=None, status=Status.OPEN, blockers=(), assignee=None):
    return CachedBead(bid, bid, status, 2, Stage.DEV, assignee, None, parent, None, blockers)


class Cache:
    phase = "p"

    def __init__(self, rows):
        self.rows = rows
        self.reads = 0
        self.closed = []

    def list(self):
        self.reads += 1
        return self.rows

    def close(self, row):
        self.closed.append(row.id)


def test_chain_closes_bottom_up_and_leaf_stays_closed(monkeypatch):
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("no bd reads")))
    cache = Cache(
        [
            bead("root"),
            bead("parent", parent="root"),
            bead("child", parent="parent", status=Status.CLOSED),
            bead("leaf"),
        ]
    )
    reports, rows, closed = close_snapshot(cache, cache.list())
    assert reports == [] and cache.closed == ["parent", "root"] and closed == {"parent", "root"}
    assert next(row for row in rows if row.id == "leaf").status == Status.OPEN


def test_open_child_or_open_blocker_hold_parent():
    cache = Cache(
        [
            bead("parent"),
            bead("open-child", parent="parent"),
            bead("other"),
            bead("blocked", blockers=("other",)),
            bead("done", parent="blocked", status=Status.CLOSED),
        ]
    )
    _, _, closed = close_snapshot(cache, cache.list())
    assert closed == set() and cache.closed == []


def test_same_pass_blocker_release_and_assignment_uses_one_snapshot():
    cache = Cache(
        [
            bead("first"),
            bead("first-child", parent="first", status=Status.CLOSED),
            bead("second", blockers=("first",)),
            bead("second-child", parent="second", status=Status.CLOSED),
            bead("work", blockers=("second",), assignee="dev"),
        ]
    )
    _, rows, closed = close_snapshot(cache, cache.list())
    actions = assign_pass(
        cache,
        [],
        lambda item, _: (
            Assign(item.id, item.assignee, item.id, "test", AssignVars(item.id, "p", "test")) if item.assignee else None
        ),
        beads=rows,
        closed_ids=closed,
    )
    assert cache.reads == 1 and cache.closed == ["first", "second"]
    assert closed == {"first", "second"}
    assert [(action.bead_id, action.to) for action in actions if isinstance(action, Assign)] == [("work", "dev")]


def test_failed_close_is_reported_and_still_blocks_ancestor_and_work():
    from atm_bd_types import ErrorId, Refusal, Report

    class FailingCache(Cache):
        def close(self, row):
            self.closed.append(row.id)
            return Refusal(ErrorId.CACHE_UNAVAILABLE, phase="p", reason="controlled failure")

    cache = FailingCache(
        [
            bead("root"),
            bead("parent", parent="root"),
            bead("done", parent="parent", status=Status.CLOSED),
            bead("work", blockers=("parent",), assignee="dev"),
        ]
    )
    reports, rows, closed = close_snapshot(cache, cache.list())
    assert cache.closed == ["parent"] and closed == set()
    assert len(reports) == 1 and isinstance(reports[0], Report)
    assert reports[0].text == "p: CACHE_UNAVAILABLE: phase=p, reason=controlled failure"
    work = next(row for row in rows if row.id == "work")
    assert work.open_blockers == ("parent",)
    assert (
        assign_pass(
            cache,
            [],
            lambda item, _: (
                Assign(item.id, item.assignee, item.id, "test", AssignVars(item.id, "p", "test"))
                if item.assignee
                else None
            ),
            beads=rows,
            closed_ids=closed,
        )
        == []
    )
