"""collectors.git driven by a fake git over a fixed commit graph: no real git, no timing."""

from __future__ import annotations

from pathlib import Path

from atm_bd.collectors import git
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok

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


def run(refs, graph=GRAPH, tips=TIPS, worktrees=""):
    runner, calls = fake(refs, graph, tips, worktrees)
    return git.collect(TRUNK, BASE, Path("/repo"), runner=runner), calls


def test_line_of_three_with_worktree_paths():
    refs = heads(s__1="A", s__2="B", s__3="C") | {"refs/remotes/origin/HEAD": ("M", "", "")}
    wt = "worktree /w/main\nbranch refs/heads/develop\n\nworktree /w/s2\nbranch refs/heads/s/2\n"
    result, calls = run(refs, worktrees=wt)
    assert [x["branch"] for x in result.data["layers"]] == ["s/1", "s/2", "s/3"]
    assert [x["worktree"] for x in result.data["layers"]] == [None, "/w/s2", None]
    assert result.data["issues"] == [] and result.data["forks"] == []
    assert sum(c[1] == "for-each-ref" for c in calls) == 1 and sum(c[1] == "worktree" for c in calls) == 1
    assert git.render(result.data).splitlines()[0] == f"stack: 3 layers on {TRUNK} (open, git) · 0 merged · 0 issues"


def test_fork_needs_rebase():
    result, _ = run(heads(s__1="A", s__2="B", s__x="X"))
    data = result.data
    assert [x["branch"] for x in data["layers"]] == ["s/1"]
    assert sorted(f["branch"] for f in data["forks"]) == ["s/2", "s/x"]
    assert "s/2 needs rebase onto s/1 (fork off s/1)" in data["issues"]
    assert "  ^ s/x" in git.render(data)


def test_remote_states():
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
    rows = {x["branch"]: x["remote"] for x in result.data["layers"] + result.data["forks"]}
    assert rows == {
        "a": "local-only",
        "b": "remote-only",
        "c": "ahead 2",
        "d": "behind 3",
        "e": "diverged",
        "f": "ahead",
        "g": "pushed",
    }
    assert "a not pushed" in result.data["issues"]


# Phase cut at D: trunk T1 (phase file) -> T2 (merge of the stack s/1 at A, s/2 at B); develop D -> L (merge of T2) -> N.
LANDED = {"T1": "D", "A": "T1", "T2": "T1 B", "B": "A", "L": "D T2", "N": "L", "U": "A", "Z": "N", "M": "N"}
LANDED_TIPS = {TRUNK: "T2", BASE: "N"}


def test_landed_with_merged_layers():
    result, _ = run(heads(s__1="A", s__2="B", main="M", later="Z"), graph=LANDED, tips=LANDED_TIPS)
    data = result.data
    assert (data["state"], data["landing"]) == ("landed", "L")
    assert [x["branch"] for x in data["merged"]] == ["s/1", "s/2"]
    assert data["layers"] == [] and data["issues"] == []
    assert git.render(data).splitlines()[0] == f"stack: 0 layers on {TRUNK} (landed at L, git) · 2 merged · 0 issues"


def test_landed_with_one_unlanded_branch():
    result, _ = run(heads(s__1="A", s__3="U"), graph=LANDED, tips=LANDED_TIPS)
    assert [x["branch"] for x in result.data["layers"]] == ["s/3"]
    assert result.data["issues"] == ["s/3 has phase commits that never landed"]


def test_branch_cut_after_landing_is_excluded():
    result, _ = run(heads(later="Z") | {"refs/heads/wip": ("Z", "", "")}, graph=LANDED, tips=LANDED_TIPS)
    assert result.data["layers"] == result.data["forks"] == result.data["merged"] == []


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
# D -> L merges F2. The fallback walk starts the phase at E1, so it claims e/1; `start` limits the phase to E2..F2.
STACKED = {"E1": "D", "EA": "E1", "E2": "E1 EA", "F1": "E2", "A": "F1", "F2": "F1 A", "L": "D F2", "W": "EA"}
STACKED_TIPS = {TRUNK: "F2", BASE: "L"}


def test_phase_cut_from_unlanded_trunk_without_start_claims_earlier_phase():
    result, _ = run(heads(e__1="EA", s__1="A", e__2="W"), graph=STACKED, tips=STACKED_TIPS)
    assert [x["branch"] for x in result.data["merged"]] == ["e/1", "s/1"]
    assert [x["branch"] for x in result.data["layers"]] == ["e/2"]


def test_start_limits_phase_to_its_own_commits():
    runner, calls = fake(heads(e__1="EA", s__1="A", e__2="W"), STACKED, STACKED_TIPS)
    result = git.collect(TRUNK, BASE, Path("/repo"), runner=runner, start="E2")
    assert (result.data["state"], result.data["landing"]) == ("landed", "L")
    assert [x["branch"] for x in result.data["merged"]] == ["s/1"]
    assert result.data["layers"] == result.data["issues"] == []
    assert ["git", "rev-list", "--first-parent", "E2..F2"] in calls


# Rand 2026-12-20: git must not wait on bd; only a landed trunk needs the start commit, resolved lazily.
def test_callable_start_is_not_called_for_an_open_trunk():
    runner, _ = fake(heads(s__1="A"), GRAPH, TIPS)

    def start():
        raise AssertionError("an open trunk never needs the start commit")

    assert git.collect(TRUNK, BASE, Path("/repo"), runner=runner, start=start).data["state"] == "open"


def test_callable_start_is_called_once_for_a_landed_trunk():
    runner, calls = fake(heads(e__1="EA", s__1="A", e__2="W"), STACKED, STACKED_TIPS)
    asked = []
    result = git.collect(TRUNK, BASE, Path("/repo"), runner=runner, start=lambda: asked.append(1) or "E2")
    assert asked == [1] and [x["branch"] for x in result.data["merged"]] == ["s/1"]
    assert ["git", "rev-list", "--first-parent", "E2..F2"] in calls


# Coordinator: with no start commit (bd unavailable, no cache) git claims no other phase's branches.
def test_unknown_start_skips_the_landing_check():
    runner, _ = fake(heads(e__1="EA", s__1="A", e__2="W"), STACKED, STACKED_TIPS)
    data = git.collect(TRUNK, BASE, Path("/repo"), runner=runner, start=lambda: None).data
    assert (data["state"], data["landing"], data["merged"], data["issues"]) == ("unknown", None, [], [])
    assert data["layers"] == data["forks"] == []  # e/1 and e/2 belong to phase e
    assert git.render(data).splitlines()[0] == (
        "stack: phase start unknown (bd unavailable); layers listed without landing check"
    )
