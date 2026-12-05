from __future__ import annotations

import subprocess
from pathlib import Path
from typing import cast

import pytest
from atm_bd.git import (
    DispatchGateFacts,
    DispatchGateWorktree,
    dispatch_gate_facts,
    dispatch_gate_fetch,
    dispatch_gate_report,
)
from atm_bd_types import ErrorId, Refusal, Report


@pytest.mark.parametrize(
    ("case", "expected_reason"),
    [
        ("branch", "branch not on origin"),
        ("worktree", "worktree missing"),
        ("conflict", "merge conflict with develop (a.py, z.py)"),
        ("base", "base branch missing"),
    ],
)
def test_dispatch_gate_returns_facts_for_each_hold_reason(case: str, expected_reason: str) -> None:
    repo = Path("/repo")
    expected_worktree = Path("/worktrees/phase")
    calls: list[list[str]] = []

    def run(argv: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[1:] == ["fetch", "origin", "--prune"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[1:4] == ["worktree", "list", "--porcelain"]:
            worktree_record = (
                "worktree /repo\nHEAD ccccccc\nbranch refs/heads/main\n"
                if case == "worktree"
                else f"worktree {expected_worktree}\nHEAD aaaaaaa\nbranch refs/heads/feature\n"
            )
            return subprocess.CompletedProcess(argv, 0, worktree_record, "")
        if argv[1] == "rev-parse":
            ref = argv[-1]
            missing = (case == "base" and "origin/develop" in ref) or (case == "branch" and "origin/feature" in ref)
            return subprocess.CompletedProcess(argv, 1 if missing else 0, "", "")
        if argv[1] == "merge-tree":
            if case == "conflict":
                output = "tree-id\x00a.py\x00z.py\x00\x001\x00a.py\x00CONFLICT\x00details\x00"
                return subprocess.CompletedProcess(argv, 1, output, "")
            return subprocess.CompletedProcess(argv, 0, "tree-id\x00", "")
        raise AssertionError(f"unexpected command: {argv}")

    facts = dispatch_gate_facts(
        repo,
        "feature",
        "main",
        "develop",
        () if case == "worktree" else (DispatchGateWorktree(str(expected_worktree), "feature", "a"),),
        phase="wave-g",
        run=run,
    )

    assert isinstance(facts, DispatchGateFacts)
    assert facts.blocked_reason("develop") == expected_reason
    assert facts.base_branch_exists is (case != "base")
    if case in {"base", "branch"}:
        assert not any(argv[1] == "merge-tree" for argv in calls)
    if case == "conflict":
        assert facts.conflicting_files == ("a.py", "z.py")
        assert [argv[-1] for argv in calls if argv[1] == "rev-parse"] == [
            "origin/feature^{commit}",
            "origin/develop^{commit}",
        ]
        merge = next(argv for argv in calls if argv[1] == "merge-tree")
        assert merge[-2:] == ["origin/main", "origin/feature"]


def test_a_held_gate_report_is_created_on_each_tick() -> None:
    facts = DispatchGateFacts(False, True, (), True)
    reports = [
        dispatch_gate_report(
            facts,
            bead_kind="dev",
            gated_kinds={"dev", "fix", "qa"},
            bead_id=f"bead-{tick}",
            phase="wave-g",
            wave="G",
            target="develop",
            phase_lead="phase-lead",
            tick=tick,
            branch="feature",
            base="develop",
            assignee="dev",
        )
        for tick in (10, 11)
    ]

    assert reports[0] is not None and reports[1] is not None
    assert reports[0].queue == "phase-lead"
    assert reports[0].text == (
        "wave-g: Problem: wave-G blocked due to branch not on origin\n"
        "Fix: Push branch feature to origin.\n"
        "Agents and tasks: dev / bead-10."
    )
    assert reports[0].key == "dispatch-gate:bead-10:10"
    assert reports[0].bead_id == "bead-10"
    assert reports[0].key != reports[1].key


def test_a_clean_gate_does_not_report() -> None:
    facts = DispatchGateFacts(True, True, (), True)
    assert (
        dispatch_gate_report(
            facts,
            bead_kind="dev",
            gated_kinds={"dev", "fix", "qa"},
            bead_id="bead-clean",
            phase="wave-g",
            wave="G",
            target="develop",
            phase_lead="phase-lead",
            tick=10,
            branch="feature",
            base="develop",
            assignee="dev",
        )
        is None
    )


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (DispatchGateFacts(True, False, (), True), "Fix: Create the worktree at <path>."),
        (DispatchGateFacts(True, True, (), False), "Fix: Push or create base develop."),
        (
            DispatchGateFacts(True, True, ("one.py", "two.py"), True),
            "Fix: Rebase feature onto develop and resolve one.py, two.py.",
        ),
    ],
)
def test_hold_report_names_the_fix_for_its_gate_reason(facts, expected: str) -> None:
    report = dispatch_gate_report(
        facts,
        bead_kind="dev",
        gated_kinds={"dev", "fix", "qa"},
        bead_id="held",
        phase="phase-g",
        wave="3",
        target="develop",
        phase_lead="lead",
        tick=1,
        branch="feature",
        base="develop",
        assignee="developer",
    )

    assert report is not None
    assert expected in report.text


@pytest.mark.parametrize("bead_kind", ["finding", "container", "land"])
def test_ungated_bead_kinds_do_not_send_hold_report(bead_kind: str) -> None:
    facts = DispatchGateFacts(False, False, ("conflict.py",), True)
    assert (
        dispatch_gate_report(
            facts,
            bead_kind=bead_kind,
            gated_kinds={"dev", "fix", "qa"},
            bead_id="bead-ungated",
            phase="wave-g",
            wave="G",
            target="develop",
            phase_lead="phase-lead",
            tick=10,
            branch="feature",
            base="develop",
            assignee="dev",
        )
        is None
    )


def test_fetch_timeout_is_bounded_and_uses_git_unavailable() -> None:
    calls: list[float] = []

    def run(argv: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs["timeout"])
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    refusal = dispatch_gate_fetch(Path("/repo"), phase="wave-g", run=run)

    assert isinstance(refusal, Refusal)
    assert cast(Refusal, refusal).id == ErrorId.GIT_UNAVAILABLE
    assert calls == [10]


def test_two_held_beads_in_one_wave_have_distinct_report_keys() -> None:
    facts = DispatchGateFacts(False, True, (), True)
    reports = [
        dispatch_gate_report(
            facts,
            bead_kind="dev",
            gated_kinds={"dev", "fix", "qa"},
            bead_id=bead_id,
            phase="wave-g",
            wave="G",
            target="develop",
            phase_lead="phase-lead",
            tick=10,
            branch="feature",
            base="develop",
            assignee="dev",
        )
        for bead_id in ("one", "two")
    ]

    report_rows = [cast(Report, report) for report in reports]
    assert [report.key for report in report_rows] == ["dispatch-gate:one:10", "dispatch-gate:two:10"]
    assert [report.bead_id for report in report_rows] == ["one", "two"]
