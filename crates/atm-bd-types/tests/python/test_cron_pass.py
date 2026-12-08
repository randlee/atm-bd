"""One test per row of the shared base cron (cron-design.html section 2)."""

from __future__ import annotations

from types import SimpleNamespace

from atm_bd.beads import CachedBead
from atm_bd.cron_pass import run
from atm_bd_types import Assign, AssignVars, ErrorId, Refusal, Report, Stage, Status, TaskFact, TaskState


def bead(
    id,
    *,
    parent=None,
    status=Status.OPEN,
    assignee: str | None = "dev",
    blockers=(),
    priority=2,
    stage=None,
    worktree="/tmp/{id}",
    base_commit="0123456789abcdef0123456789abcdef01234567",
):
    stage = stage or (Stage.DEV if assignee else Stage.OTHER)  # an unassigned bead is a container by default
    return CachedBead(
        id,
        id,
        status,
        priority,
        stage,
        assignee,
        None,
        parent,
        None,
        tuple(blockers),
        None,
        (worktree.format(id=id) if "{id}" in worktree else worktree) if worktree is not None else None,
        base_commit,
    )


def task(bead_id, assignee="dev", state=TaskState.ASSIGNED):
    return TaskFact(bead_id or "other-work", assignee, state, bead_id)


def assign(row, _by_id=None):
    return Assign(
        f"assign:{row.id}",
        row.assignee or "",
        row.id,
        "dev.j2",
        AssignVars(row.id, "p", "lite"),
    )


class FakeCache:
    def __init__(self, rows, *, fail=(), refuse_list=False):
        self.rows, self.fail, self.refuse_list = rows, set(fail), refuse_list
        self.closed: list[str] = []
        self.lists = 0

    def list(self):
        self.lists += 1
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase="p", reason="busy") if self.refuse_list else self.rows

    def close(self, bead: CachedBead):
        if bead.id in self.fail:
            return Refusal(ErrorId.CACHE_UNAVAILABLE, phase="p", reason="write failed")
        self.closed.append(bead.id)
        return None


def assigned(actions):
    return [action.bead_id for action in actions if isinstance(action, Assign)]


CLOSED = Status.CLOSED


def test_one_tick_reads_the_cache_with_one_list():
    cache = FakeCache([bead("a"), bead("p", assignee=None), bead("c", parent="p", status=CLOSED)])
    run(cache, [], assign)
    assert cache.lists == 1


def test_close_pass_closes_every_parent_with_no_open_child_bottom_up_in_one_run():
    rows = [
        bead("phase", assignee=None),
        bead("sprint", parent="phase", assignee=None),
        bead("dev", parent="sprint", status=CLOSED),
        bead("qa", parent="sprint", status=CLOSED),
    ]
    cache = FakeCache(rows)
    assert run(cache, [], lambda *_: None) == []
    assert cache.closed == ["sprint", "phase"]  # the phase's last child closed earlier in this run


def test_close_pass_leaves_a_parent_with_an_open_child_and_never_closes_a_childless_bead():
    rows = [bead("sprint", assignee=None), bead("dev", parent="sprint", status=CLOSED), bead("qa", parent="sprint")]
    cache = FakeCache([*rows, bead("lone", status=Status.IN_PROGRESS)])
    run(cache, [], lambda *_: None)
    assert cache.closed == []


def test_close_pass_leaves_a_parent_with_an_assignee_to_its_assignee():
    rows = [bead("sprint", assignee="lead", stage=Stage.OTHER), bead("dev", parent="sprint", status=CLOSED)]
    cache = FakeCache(rows)
    run(cache, [], lambda *_: None)
    assert cache.closed == []


def test_close_pass_leaves_a_parent_of_a_stage_that_carries_a_task_and_closes_a_container():
    for stage, closed in ((Stage.DEV, []), (Stage.QA, []), (Stage.OTHER, ["sprint"])):
        cache = FakeCache([bead("sprint", assignee=None, stage=stage), bead("dev", parent="sprint", status=CLOSED)])
        run(cache, [], lambda *_: None)
        assert cache.closed == closed


def test_close_pass_closes_only_a_ready_parent_by_the_same_test_as_the_assign_pass():
    rows = [bead("sprint", assignee=None, blockers=["elsewhere"]), bead("dev", parent="sprint", status=CLOSED)]
    cache = FakeCache(rows)
    run(cache, [], lambda *_: None)
    assert cache.closed == []  # bd does not list a blocked parent as ready


def test_assign_pass_assigns_each_assignable_bead_to_its_named_assignee():
    actions = run(FakeCache([bead("a", assignee="dev"), bead("b", assignee="qa")]), [], assign)
    assert [(action.bead_id, action.to) for action in actions] == [("a", "dev"), ("b", "qa")]


def test_assign_pass_sets_worktree_and_stack_top_base_or_poured_base():
    stack = SimpleNamespace(stack=SimpleNamespace(layers=[SimpleNamespace(head="top")]))
    actions = run(FakeCache([bead("stacked", base_commit="poured")]), [], assign, stack=stack)
    assert [(action.vars.worktree_path, action.vars.base_commit) for action in actions] == [
        ("/tmp/stacked", "top"),
    ]
    [plain] = run(FakeCache([bead("plain", base_commit="plain-base")]), [], assign)
    assert plain.vars.base_commit == "plain-base"


def test_assign_pass_reports_missing_metadata_per_bead_and_continues():
    rows = [bead("missing-worktree", worktree=None), bead("missing-base", base_commit=None), bead("good")]
    actions = run(FakeCache(rows), [], assign)
    by_key = {action.key: action for action in actions}
    assert by_key["cron:params:missing-worktree"] == Report(
        "cron:params:missing-worktree",
        "config",
        "missing-worktree",
        "bead metadata must include worktree and base_commit",
    )
    assert by_key["cron:params:missing-base"] == Report(
        "cron:params:missing-base", "config", "missing-base", "bead metadata must include worktree and base_commit"
    )
    assert isinstance(by_key["assign:good"], Assign) and by_key["assign:good"].bead_id == "good"


def test_assign_pass_walks_an_unsorted_cache_list_by_priority_then_id_and_stops_at_the_agents_queue_limit():
    rows = [bead("c", priority=3), bead("b", priority=1), bead("a", priority=1), bead("z", assignee="qa", priority=9)]
    assert assigned(run(FakeCache(rows), [], assign)) == ["a", "b", "z"]  # dev's queue of 2 is full before "c"


def test_cap_counts_assigned_and_active_tasks_with_or_without_a_bead_and_not_complete_ones():
    rows = [bead("a"), bead("b")]
    one_each = [task(None, state=TaskState.ASSIGNED), task(None, state=TaskState.ACTIVE)]
    assert assigned(run(FakeCache(rows), one_each, assign)) == []
    done = [task(None, state=TaskState.COMPLETE), task(None, state=TaskState.COMPLETE)]
    assert assigned(run(FakeCache(rows), done, assign)) == ["a", "b"]


def test_a_bead_with_an_open_task_is_not_assigned_and_a_complete_task_does_not_count():
    rows = [bead("a"), bead("b")]
    tasks = [task("a", state=TaskState.ACTIVE), task("b", state=TaskState.COMPLETE)]
    assert assigned(run(FakeCache(rows), tasks, assign)) == ["b"]


def test_only_open_beads_are_assignable():
    rows = [bead("a", status=Status.IN_PROGRESS), bead("b", status=CLOSED), bead("c", status=Status.BLOCKED)]
    assert run(FakeCache(rows), [], assign) == []


def test_a_blocked_bead_is_skipped_until_its_blocker_closes():
    assert run(FakeCache([bead("a", blockers=["x"])]), [], assign) == []


def test_a_blocker_closed_by_this_runs_close_pass_unblocks_the_bead():
    rows = [
        bead("sprint", assignee=None),
        bead("dev", parent="sprint", status=CLOSED),
        bead("next", blockers=["sprint"]),
    ]
    assert assigned(run(FakeCache(rows), [], lambda row, _: assign(row) if row.id == "next" else None)) == ["next"]


def test_a_bead_whose_blockers_close_failed_is_skipped():
    rows = [
        bead("sprint", assignee=None),
        bead("dev", parent="sprint", status=CLOSED),
        bead("next", blockers=["sprint"]),
    ]
    cache = FakeCache(rows, fail=["sprint"])
    assert run(cache, [], lambda row, _: assign(row) if row.id == "next" else None) == []
    assert cache.closed == []


def test_a_bead_the_builder_returns_nothing_for_is_skipped_without_a_report():
    assert run(FakeCache([bead("a"), bead("b", assignee=None)]), [], lambda *_: None) == []


def test_a_bead_the_builder_accepts_but_has_no_assignee_is_reported():
    actions = run(FakeCache([bead("a", assignee=None)]), [], assign)
    assert actions == [Report("cron:params:a", "config", "a", "bead has no assignee")]


def test_a_builders_report_is_passed_through_and_does_not_count_toward_the_cap():
    rows = [bead("a", priority=1), bead("b"), bead("c")]
    note = Report("lite-cron:params:a", "config", "a", "policy.toml dev_template is required.")
    actions = run(FakeCache(rows), [], lambda row, _: note if row.id == "a" else assign(row))
    assert actions[0] == note and assigned(actions) == ["b", "c"]


def test_a_refused_cache_read_is_reported_and_stops_the_run():
    cache = FakeCache([bead("a")], refuse_list=True)
    actions = run(cache, [], assign)
    assert [action.key for action in actions] == ["cron:read"] and cache.closed == []


def test_an_agents_queue_is_twice_its_roster_task_limit_and_one_when_the_roster_names_none():
    rows = [bead(f"q{n}", assignee="qa") for n in range(7)] + [bead(f"d{n}") for n in range(3)]
    actions = run(FakeCache(rows), [task(None, "qa", TaskState.ACTIVE)], assign, limits={"qa": 3})
    assert assigned(actions) == ["d0", "d1", "q0", "q1", "q2", "q3", "q4"]  # qa: 1 held + 5 = 2 x 3


def test_only_beads_under_the_phase_epic_are_closed_or_assigned_and_the_builder_sees_the_whole_list():
    rows = [
        bead("epic", assignee=None),
        bead("sprint", parent="epic", assignee=None),
        bead("dev", parent="sprint", status=CLOSED),
        bead("next", parent="epic"),
        bead("other-epic", assignee=None),
        bead("other-done", parent="other-epic", status=CLOSED),
        bead("stray"),
    ]
    cache, seen = FakeCache(rows), []
    actions = run(cache, [], lambda row, by_id: seen.append(len(by_id)) or assign(row), root="epic")
    assert assigned(actions) == ["next"] and cache.closed == ["sprint"] and seen == [7, 7]  # "epic" and "next"


def test_the_phase_epic_closes_by_the_same_rule_when_all_its_children_are_closed():
    done = [bead("epic", assignee=None), bead("sprint", parent="epic", status=CLOSED)]
    cache = FakeCache(done)
    assert run(cache, [], lambda *_: None, root="epic") == [] and cache.closed == ["epic"]
    for kept in (bead("epic"), bead("epic", assignee=None, blockers=["elsewhere"])):  # an assignee, an open blocker
        cache = FakeCache([kept, done[1]])
        run(cache, [], lambda *_: None, root="epic")
        assert cache.closed == []
