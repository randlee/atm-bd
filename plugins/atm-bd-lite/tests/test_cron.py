from __future__ import annotations

import re
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd.beads import CachedBead
from atm_bd_types import Assign, ErrorId, Params, Refusal, Report, Stage, Status

from .hook_support import load

cron = load("atm-bd-cron-impl.py")
SHA = "0123456789abcdef0123456789abcdef01234567"
TEMPLATE = "templates/dev.xml.j2"


def test_phase_review_targets_phase_end_land_fixes() -> None:
    formula_path = (
        Path(__file__).resolve().parents[1] / "formulas" / "phase-end.formula.toml.j2"
    )
    formula = formula_path.read_text(encoding="utf-8").split("---", 2)[2]
    rendered = re.sub(r"\{\{\s*parent\s*\}\}", "phase", formula)
    rendered = re.sub(r"\{\{\s*ref\s*\}\}", "end", rendered)
    rendered = re.sub(r"\{\{\s*[^}]+\}\}", "phase", rendered)
    steps = tomllib.loads(rendered)["steps"]
    phase_review = next(step for step in steps if step["id"] == "phase_review")
    phase_triage = next(step for step in steps if step["id"] == "phase_triage")

    assert phase_review["metadata"]["sprint_bead"] == "phase.end-land_fixes"
    assert phase_triage["metadata"]["qa_bead"] == "phase.end-phase_review"


def cached(stage=Stage.DEV, **changes):
    values = {
        "id": "t1",
        "title": "task",
        "status": Status.OPEN,
        "priority": 1,
        "stage": stage,
        "assignee": "dev",
        "branch": "feature/1",
        "parent_id": None,
        "checked_bead": None,
        "open_blockers": (),
        "worktree": "/tmp/t1",
        "base_commit": SHA,
        "template": TEMPLATE,
    }
    values.update(changes)
    return CachedBead(**values)


def facts(*, repo="org/repo", layers=()):
    phase_file = SimpleNamespace(
        profile="lite",
        key=lambda name: {"team": "team", "root": None, "repo": repo}.get(name),
    )
    stack = (
        SimpleNamespace(stack=SimpleNamespace(layers=list(layers))) if layers else None
    )
    return SimpleNamespace(phase="lite", tasks=[], phase_file=phase_file, stack=stack)


class FakeCache:
    def __init__(self, rows):
        self.rows, self.closed, self.journaled = rows, False, []

    def list(self):
        return self.rows

    def close(self, item):
        self.journaled.append(item.id)

    def close_handle(self):
        self.closed = True


@pytest.mark.parametrize(
    "stage,review",
    [
        (Stage.DEV, None),
        (Stage.FIX, None),
        (Stage.QA, "qa"),
        (Stage.LAND, "land"),
        (Stage.OTHER, None),
    ],
)
def test_build_uses_bead_template_and_adds_only_qa_or_land_review(stage, review):
    layer = SimpleNamespace(branch="feature/1", pr=7, head=SHA)
    item = cached(stage, checked_bead="dev")
    rows = {"t1": item, "dev": cached(Stage.DEV, id="dev")}
    action = cron.build(item, rows, facts(layers=[layer]), Params([]))
    assert isinstance(action, Assign) and action.template == TEMPLATE
    assert (action.vars.review is not None) == (review is not None)
    if review == "qa":
        assert action.vars.review.branch == "feature/1"
    if review == "land":
        assert action.vars.review.pr_number == 7


def test_build_skips_bead_without_template():
    assert cron.build(cached(template=None), {}, facts(), Params([])) is None


@pytest.mark.parametrize(
    "item,repo,layers",
    [
        (cached(Stage.QA, checked_bead="dev"), "org/repo", ()),
        (cached(Stage.LAND), None, (SimpleNamespace(branch="main", pr=7, head=SHA),)),
    ],
)
def test_build_reports_missing_review_data(item, repo, layers):
    result = cron.build(item, {}, facts(repo=repo, layers=layers), Params([]))
    assert isinstance(result, Report) and result.queue == "config"
    assert result.text == "Missing repo or layer data."


def test_decide_reports_cache_refusal_without_opening_a_handle(monkeypatch):
    error = Refusal(ErrorId.CACHE_UNAVAILABLE, phase="lite", reason="offline")
    monkeypatch.setattr(cron.shared_atm, "read_task_limits", lambda *_: {})
    result = cron.decide(facts(), Params([]), lambda _phase: error)
    assert len(result) == 1 and isinstance(result[0], Report)
    assert result[0].key == "cron:read"


def test_decide_dispatches_ready_bead_and_closes_cache(monkeypatch):
    cache = FakeCache([cached()])
    teams = []
    monkeypatch.setattr(
        cron.shared_atm, "read_task_limits", lambda team, *_: teams.append(team) or {}
    )
    result = cron.decide(facts(), Params([]), lambda phase: cache)
    assert len(result) == 1 and isinstance(result[0], Assign)
    assert result[0].to == "dev" and result[0].template == TEMPLATE
    assert teams == ["team"] and cache.closed


@pytest.mark.parametrize(
    "changes,message",
    [
        ({"assignee": None}, "bead has no assignee"),
        ({"worktree": None}, "bead metadata must include worktree and base_commit"),
    ],
)
def test_decide_reports_missing_assignment_fields(monkeypatch, changes, message):
    cache = FakeCache([cached(**changes)])
    monkeypatch.setattr(cron.shared_atm, "read_task_limits", lambda *_: {})
    result = cron.decide(facts(), Params([]), lambda _phase: cache)
    assert len(result) == 1 and isinstance(result[0], Report)
    assert result[0].text == message and cache.closed
