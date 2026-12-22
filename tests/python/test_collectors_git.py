"""collectors.git driven by a fake git over a fixed commit graph: no real git, no timing."""

from __future__ import annotations

from pathlib import Path

from atm_bd import queues
from atm_bd.collectors import git
from atm_bd.command import CommandFailed, Err, Ok, Output

TRUNK, BASE = "integrate/phase-f", "origin/develop"


def fake(refs: dict[str, tuple[str, str, str]], parents: dict[str, str], tips: dict[str, str], worktrees: str = ""):
    """`refs`: refname -> (sha, upstream, track). `parents`: sha -> "first-parent [other parent]". `tips`: rev -> sha.
    Ancestry, rev-list and for-each-ref filtering are computed from `parents`."""
    calls: list[list[str]] = []

    def anc(lower: str, upper: str) -> bool:
        return upper == lower or any(anc(lower, p) for p in parents.get(upper, "").split())

    def first_parents(sha: str) -> list[str]:
        out = []
        while sha:
            out.append(sha)
            sha = (parents.get(sha, "").split() or [""])[0]
        return out

    def keep(sha: str, flag: str, rev: str) -> bool:
        rev = tips.get(rev, rev)
        return {
            "--contains": anc(rev, sha),
            "--no-contains": not anc(rev, sha),
            "--merged": anc(sha, rev),
            "--no-merged": not anc(sha, rev),
        }[flag]

    def runner(argv, fix, *, cwd, timeout_s, ok_codes=(0,)):
        calls.append(argv)
        sub = argv[1]
        if sub == "rev-parse":
            return Ok(Output(0, "".join(tips[n] + "\n" for n in argv[2:])))
        if sub == "merge-base":
            return Ok(Output(0 if anc(argv[3], argv[4]) else 1, ""))
        if sub == "rev-list":
            low, _, high = argv[-1].partition("..")
            shas = [x for x in first_parents(high or low) if not high or (anc(low, x) and x != low)]
            return Ok(Output(0, "\n".join(shas) + "\n"))
        if sub == "for-each-ref":
            pairs = [(argv[i], argv[i + 1]) for i in range(2, len(argv) - 3, 2)]
            rows = [
                f"{ref}\t{sha}\t{up}\t{tr}"
                for ref, (sha, up, tr) in refs.items()
                if all(keep(sha, f, rev) for f, rev in pairs)
            ]
            return Ok(Output(0, "\n".join(rows) + "\n"))
        if sub == "worktree":
            return Ok(Output(0, worktrees))
        raise AssertionError(argv)

    return runner, calls


def heads(**shas: str) -> dict[str, tuple[str, str, str]]:
    """Local branch pushed at the same sha: sprint names use '__' for '/'."""
    out = {}
    for name, sha in shas.items():
        branch = name.replace("__", "/")
        out[f"refs/heads/{branch}"] = (sha, f"origin/{branch}", "")
        out[f"refs/remotes/origin/{branch}"] = (sha, "", "")
    return out


GRAPH = {"T": "D", "A": "T", "B": "A", "C": "B", "M": "D", "X": "A"}
TIPS = {TRUNK: "T", BASE: "D"}


def run(refs, graph=GRAPH, tips=TIPS, worktrees="", start=None):
    runner, calls = fake(refs, graph, tips, worktrees)
    return git.collect(TRUNK, BASE, Path("/repo"), runner=runner, start=start), calls


def test_line_of_three():
    """REQ-ABD-0100: stack layers are the branches whose history contains the trunk."""
    # Layer 9 (owner: "clean the collectors"): worktree paths and fork rows were never printed, so git no longer
    # reads them; the stack line is formatted in queues.
    refs = heads(s__1="A", s__2="B", s__3="C") | {"refs/remotes/origin/HEAD": ("M", "", "")}
    result, calls = run(refs)
    assert [x["branch"] for x in result.data["layers"]] == ["s/1", "s/2", "s/3"]
    assert result.data["issues"] == []
    assert sum(c[1] == "for-each-ref" for c in calls) == 1 and not any(c[1] == "worktree" for c in calls)
    assert queues._stack_line(TRUNK, result.data) == f"3 layers on {TRUNK} (open, git) · 0 merged · 0 issues"


def test_fork_needs_rebase():
    """REQ-ABD-0100: a branch containing the trunk off the line is reported against the stack."""
    result, _ = run(heads(s__1="A", s__2="B", s__x="X"))
    data = result.data
    assert [x["branch"] for x in data["layers"]] == ["s/1"]
    assert "s/2 needs rebase onto s/1 (fork off s/1)" in data["issues"]
    assert "s/x needs rebase onto s/1 (fork off s/1)" in data["issues"]


def test_remote_states():
    """REQ-ABD-0100: each layer is marked with whether it is pushed."""
    refs = {
        "refs/heads/a": ("A", "", ""),
        "refs/remotes/origin/b": ("A", "", ""),
        "refs/heads/c": ("B", "origin/c", "[ahead 2]"),
        "refs/remotes/origin/c": ("A", "", ""),
        "refs/heads/d": ("A", "origin/d", "[behind 3]"),
        "refs/remotes/origin/d": ("B", "", ""),
        "refs/heads/e": ("B", "origin/e", "[ahead 1, behind 1]"),
        "refs/remotes/origin/e": ("X", "", ""),
        "refs/heads/f": ("B", "origin/other", "[ahead 1]"),
        "refs/remotes/origin/f": ("A", "", ""),
        "refs/heads/g": ("A", "", ""),
        "refs/remotes/origin/g": ("A", "", ""),
    }
    result, _ = run(refs)
    # Layer 9: only "not pushed" (local-only) was ever printed; the other remote states are no longer computed.
    assert [issue for issue in result.data["issues"] if issue.endswith("not pushed")] == ["a not pushed"]


# Phase cut at D: trunk T1 (phase file) -> T2 (merge of the stack s/1 at A, s/2 at B); develop D -> L (merge of T2) -> N.
LANDED = {"T1": "D", "A": "T1", "T2": "T1 B", "B": "A", "L": "D T2", "N": "L", "U": "A", "Z": "N", "M": "N"}
LANDED_TIPS = {TRUNK: "T2", BASE: "N"}


def test_landed_with_merged_layers():
    result, _ = run(heads(s__1="A", s__2="B", main="M", later="Z"), graph=LANDED, tips=LANDED_TIPS, start="D")
    data = result.data
    assert (data["state"], data["landing"]) == ("landed", "L")
    assert [x["branch"] for x in data["merged"]] == ["s/1", "s/2"]
    assert data["layers"] == [] and data["issues"] == []
    assert queues._stack_line(TRUNK, data) == f"0 layers on {TRUNK} (landed at L, git) · 2 merged · 0 issues"


def test_landed_with_one_unlanded_branch():
    result, _ = run(heads(s__1="A", s__3="U"), graph=LANDED, tips=LANDED_TIPS, start="D")
    assert [x["branch"] for x in result.data["layers"]] == ["s/3"]
    assert result.data["issues"] == ["s/3 has phase commits that never landed"]


def test_landed_without_start_has_no_fallback_walk():
    # Owner 12-20 ("option" changes): no fallback walk; without a start commit only the trunk tip bounds the phase.
    result, calls = run(heads(s__1="A", s__2="B"), graph=LANDED, tips=LANDED_TIPS)
    assert result.data["merged"] == [] and ["git", "rev-list", "--first-parent", "L"] not in calls


def test_branch_cut_after_landing_is_excluded():
    result, _ = run(heads(later="Z") | {"refs/heads/wip": ("Z", "", "")}, graph=LANDED, tips=LANDED_TIPS, start="D")
    assert result.data["layers"] == result.data["issues"] == result.data["merged"] == []


def test_trunk_without_own_commits_finds_sprint_not_merged_branch():
    graph = {"S": "D", "D": "P", "Y": "P"}
    tips = {TRUNK: "D", BASE: "D"}
    refs = heads(s__1="S", done="D") | {"refs/heads/old": ("P", "", "")}
    result, _ = run(refs, graph=graph, tips=tips)
    assert [x["branch"] for x in result.data["layers"]] == ["s/1"] and result.data["state"] == "open"


def test_git_failure_is_a_failure_with_fix():
    def runner(argv, fix, **_):
        return Err(CommandFailed("command_failed", tuple(argv), 128, "fatal: bad revision", fix))

    result = git.collect(TRUNK, BASE, Path("/repo"), runner=runner)
    assert result.data is None and result.failure.source == "git"
    assert result.failure.error == "git rev-parse: fatal: bad revision"
    assert TRUNK in result.failure.fix


# Phase f cut at E2 from phase e's unlanded trunk (E1 -> E2 merges e/1 at EA); f: F1 -> F2 merges s/1 at A; develop
# D -> L merges F2. `start` limits the phase to E2..F2 (owner 12-20: no fallback walk without a start commit).
STACKED = {"E1": "D", "EA": "E1", "E2": "E1 EA", "F1": "E2", "A": "F1", "F2": "F1 A", "L": "D F2", "W": "EA"}
STACKED_TIPS = {TRUNK: "F2", BASE: "L"}


def test_start_limits_phase_to_its_own_commits():
    """REQ-ABD-0100: the git collector uses the phase start commit it is given."""
    runner, calls = fake(heads(e__1="EA", s__1="A", e__2="W"), STACKED, STACKED_TIPS)
    result = git.collect(TRUNK, BASE, Path("/repo"), runner=runner, start="E2")
    assert (result.data["state"], result.data["landing"]) == ("landed", "L")
    assert [x["branch"] for x in result.data["merged"]] == ["s/1"]
    assert result.data["layers"] == result.data["issues"] == []
    assert ["git", "rev-list", "--first-parent", "E2..F2"] in calls
