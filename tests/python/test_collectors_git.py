"""collectors.git driven by a fake git over a fixed commit graph: no real git, no timing."""
from __future__ import annotations

from pathlib import Path

from atm_bd.collectors import git
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok

TRUNK, BASE = "integrate/phase-f", "origin/develop"


def fake(refs: dict[str, tuple[str, str, str]], parents: dict[str, str], tips: dict[str, str], worktrees: str = ""):
    """`refs`: refname -> (sha, upstream, track). `parents`: sha -> parent sha (a line history per sha).
    `tips`: rev name -> sha. Ancestry and for-each-ref filtering are computed from `parents`."""
    calls: list[list[str]] = []

    def anc(lower: str, upper: str) -> bool:
        while upper and upper != lower:
            upper = parents.get(upper, "")
        return upper == lower

    def runner(argv, fix, *, cwd, timeout_s, ok_codes=(0,)):
        calls.append(argv)
        sub = argv[1]
        if sub == "rev-parse":
            return Ok(Output(0, "".join(tips[n] + "\n" for n in argv[2:])))
        if sub == "merge-base":
            return Ok(Output(0 if anc(argv[3], argv[4]) else 1, ""))
        if sub == "for-each-ref":
            t, b = tips[argv[3]], tips[argv[7]]
            rows = [f"{ref}\t{sha}\t{up}\t{tr}" for ref, (sha, up, tr) in refs.items()
                    if anc(t, sha) and not anc(sha, t) and not anc(sha, b)]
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
    assert git.render(result.data).splitlines()[0] == f"stack: 3 layers on {TRUNK} (git) · 0 issues"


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
        "refs/heads/c": ("B", "origin/c", "[ahead 2]"), "refs/remotes/origin/c": ("A", "", ""),
        "refs/heads/d": ("A", "origin/d", "[behind 3]"), "refs/remotes/origin/d": ("B", "", ""),
        "refs/heads/e": ("B", "origin/e", "[ahead 1, behind 1]"), "refs/remotes/origin/e": ("X", "", ""),
        "refs/heads/f": ("B", "origin/other", "[ahead 1]"), "refs/remotes/origin/f": ("A", "", ""),
        "refs/heads/g": ("A", "", ""), "refs/remotes/origin/g": ("A", "", ""),
    }
    result, _ = run(refs)
    rows = {x["branch"]: x["remote"] for x in result.data["layers"] + result.data["forks"]}
    assert rows == {"a": "local-only", "b": "remote-only", "c": "ahead 2", "d": "behind 3", "e": "diverged",
                    "f": "ahead", "g": "pushed"}
    assert "a not pushed" in result.data["issues"]


def test_landed_trunk_has_no_layers():
    result, calls = run(heads(s__1="A", main="M"), graph=GRAPH | {"D2": "T"}, tips={TRUNK: "T", BASE: "D2"})
    assert result.data == {"trunk": TRUNK, "state": "landed", "layers": [], "forks": [], "issues": []}
    assert [c[1] for c in calls] == ["rev-parse", "merge-base"]
    assert git.render(result.data) == f"stack: {TRUNK} landed (git) · 0 layers"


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
