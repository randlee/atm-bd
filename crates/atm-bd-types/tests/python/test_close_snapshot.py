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


def test_failed_preparation_reports_refusal_without_delivery_entry(tmp_path):
    from types import SimpleNamespace

    from atm_bd import bead as typed_bead
    from atm_bd.cron import prepare_actions
    from atm_bd.cron_execute import execute

    held = typed_bead("work", Status.OPEN, Stage.DEV, "dev", open_blockers=["blocker"])
    facts = SimpleNamespace(beads=[held], phase_file=SimpleNamespace(phase_lead="lead"))
    action = Assign("work", "dev", "work", "dev.xml", AssignVars("work", "p", "test"))
    prepared = prepare_actions([action], facts, SimpleNamespace(), tmp_path, "lead")
    assert len(prepared) == 1
    assert prepared[0].text == "BEAD_NOT_READY: bead=work, ids=blocker"
    state = tmp_path / "state"
    outcomes = execute(prepared, tmp_path, tmp_path, state, "lead", "team")
    assert len(outcomes) == 1 and outcomes[0].kind == "OUTPUT"
    assert not (state / "executed.json").exists()


def test_core_tick_closes_before_two_profiles_decide_from_one_native_snapshot(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import bead as typed_bead
    from atm_bd import cron, cron_collect, cron_execute

    views = [
        {
            "bead": {"id": "parent", "status": "open", "priority": 2, "labels": ["stage:other"], "metadata": {}},
            "blocked": [],
        },
        {
            "bead": {
                "id": "child",
                "status": "closed",
                "priority": 2,
                "labels": ["stage:dev"],
                "metadata": {},
                "dependencies": [{"type": "parent-child", "depends_on_id": "parent"}],
            },
            "blocked": [],
        },
        {
            "bead": {
                "id": "work",
                "status": "open",
                "priority": 2,
                "labels": ["stage:dev"],
                "assignee": "dev",
                "metadata": {"phase_bead": "phase"},
            },
            "blocked": ["parent"],
        },
    ]

    class Native:
        def __init__(self):
            self.reads = 0
            self.writes = []

        def sync(self, phase, timeout):
            return {}

        def list(self, phase):
            self.reads += 1
            return {"rows": views}

        def write(self, *args):
            self.writes.append(args)

        def close(self):
            pass

    class Store:
        def __init__(self):
            self.cache = Native()

        def drain(self):
            return []

        def list(self, phase):
            result = []
            for view in self.cache.list(phase)["rows"]:
                row = view["bead"]
                parent = next(
                    (x["depends_on_id"] for x in row.get("dependencies", []) if x["type"] == "parent-child"), None
                )
                result.append(
                    typed_bead(
                        row["id"],
                        Status.parse(row["status"]),
                        Stage.parse(row["labels"][0][6:]),
                        row.get("assignee"),
                        open_blockers=view["blocked"],
                        phase="phase",
                        title=row["id"],
                        priority=row["priority"],
                        parent_id=parent,
                    )
                )
            return result

    captured = []

    def collect(phase, phase_file, store, repo, closed, roles):
        return SimpleNamespace(
            phase=phase,
            phase_file=phase_file,
            beads=store.list(phase),
            closed_ids=sorted(closed),
            agent_roles=roles,
            tasks=[],
        ), None

    monkeypatch.setattr(cron_collect, "collect", collect)
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: None)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead", "dev": "dev"})
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: captured.extend(actions) or [])
    monkeypatch.setattr(cron_execute, "acknowledge_outputs", lambda *_: None)
    phase_file = SimpleNamespace(phase_lead="lead", key=lambda name: "team" if name == "team" else "phase")
    profile = SimpleNamespace(skill=lambda: "test-profile")
    for profile_name in ("lite", "extension"):
        store = Store()

        def decide(facts, params, profile_name=profile_name):
            assert facts.closed_ids == ["parent"]
            work = next(item for item in facts.beads if item.id == "work")
            assert work.open_blockers == [] and facts.agent_roles["dev"] == "dev"
            return [Assign("work", "dev", "work", "dev.xml", AssignVars("work", "p", profile_name))]

        reply = cron._tick("p", tmp_path / profile_name, store, phase_file, decide, profile=profile)
        assert reply == {"result": "pass-through"}
        assert store.cache.reads == 1
        assert [write[0] for write in store.cache.writes] == ["parent"]
    assert [action.bead_id for action in captured if isinstance(action, Assign)] == ["work", "work"]


def test_public_service_exports():
    from atm_bd import close_pass, prepare_assignment
    from atm_bd.assignment import prepare_assignment as implementation
    from atm_bd.cron import close_pass as close_implementation

    assert close_pass is close_implementation
    assert prepare_assignment is implementation


def test_core_tick_uses_actual_store_conversion_on_one_snapshot(tmp_path, monkeypatch):
    import importlib
    import os
    import sys
    from types import SimpleNamespace

    from atm_bd import cron, cron_collect, cron_execute
    from atm_bd_lite import cron as lite_cron
    from atm_bd_types import Params
    from atm_bd_types._native import _phase_file

    monkeypatch.setitem(sys.modules, "bd_cache_rs", SimpleNamespace(CacheError=RuntimeError))
    store_module = importlib.import_module("atm_bd.store.cache")
    rows = [
        {
            "bead": {
                "id": "root",
                "status": "open",
                "priority": 2,
                "labels": ["stage:other"],
                "metadata": {"branch": "topic", "base_commit": "develop"},
            },
            "blocked": [],
        },
        {
            "bead": {
                "id": "parent",
                "status": "open",
                "priority": 2,
                "labels": ["stage:other"],
                "dependencies": [{"type": "parent-child", "depends_on_id": "root"}],
            },
            "blocked": [],
        },
        {
            "bead": {
                "id": "child",
                "status": "closed",
                "priority": 2,
                "labels": ["stage:dev"],
                "dependencies": [{"type": "parent-child", "depends_on_id": "parent"}],
            },
            "blocked": [],
        },
        {
            "bead": {
                "id": "work",
                "title": "Work",
                "status": "open",
                "priority": 1,
                "labels": ["stage:dev"],
                "assignee": "dev",
                "metadata": {"phase_bead": "root"},
                "dependencies": [{"type": "parent-child", "depends_on_id": "root"}],
            },
            "blocked": ["parent"],
        },
    ]

    class Native:
        def __init__(self):
            self.reads = 0
            self.writes = []

        def drain(self, *_):
            pass

        def unannounced_escalations(self):
            return []

        def sync(self, *_):
            return {}

        def list(self, phase):
            self.reads += 1
            return {"rows": rows}

        def write(self, *args):
            self.writes.append(args)

        def close(self):
            pass

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "bd.log"
    wrapper = bin_dir / "bd"
    wrapper.write_text(f"#!/bin/sh\necho called >> '{log}'\nexit 1\n")
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.setattr(cron_collect, "collect_tasks", lambda *_: [])
    monkeypatch.setattr(cron_collect, "collect_dispatch_gates", lambda *_: {})
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: Params([("dev_template", "dev.xml")]))
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead", "dev": "dev"})
    sent = []
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: sent.extend(actions) or [])
    monkeypatch.setattr(cron_execute, "acknowledge_outputs", lambda *_: None)
    templates = [("/r/t/a", "/r/t", b"x")] * 5
    phase_file = _phase_file("test", "lead", templates, [("team", "team"), ("root", "root")])
    native = Native()
    store = store_module.CacheStore(native, "p")
    profile = SimpleNamespace(skill=lambda: "test")

    def decide(facts, params):
        assert facts.closed_ids == ["parent"]
        assert facts.agent_roles == {"lead": "lead", "dev": "dev"}
        work = next(item for item in facts.beads if item.id == "work")
        assert (work.title, work.priority, work.parent_id, work.open_blockers) == ("Work", 1, "root", [])
        assert (work.branch, work.base) == ("topic", "develop")
        return lite_cron.decide(facts, params)

    assert cron._tick("p", tmp_path, store, phase_file, decide, profile=profile) == {"result": "pass-through"}
    assert native.reads == 1
    assert [write[0] for write in native.writes] == ["parent"]
    assert [a.bead_id for a in sent if isinstance(a, Assign)] == ["work"]
    assert not log.exists()
