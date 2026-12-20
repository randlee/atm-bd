"""stack_layers driven by a fixed fake runner: no real git, no timing."""
from __future__ import annotations

import json
from pathlib import Path

from atm_bd.orchestration import stack_layers
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok

TRUNK = "integrate/phase-f"
REPO = Path("/repo")


def fake(refs: str, ancestry: set[tuple[str, str]], *, own: str = "c1\nc2\n", worktrees: str = "", extra=None):
    """`ancestry` holds (lower, upper) sha pairs where lower is an ancestor of upper; every sha contains itself."""
    calls: list[list[str]] = []

    def runner(argv, fix, *, cwd=None, ok_codes=(0,), **_):
        calls.append(list(argv))
        key = tuple(argv[:3])
        if extra and argv[0] in extra:
            return extra[argv[0]](argv)
        if key[:2] == ("git", "rev-list"):
            return Ok(Output(0, own))
        if key[:2] == ("git", "rev-parse"):
            return Ok(Output(0, "T\n"))
        if key[:2] == ("git", "for-each-ref"):
            return Ok(Output(0, refs))
        if key == ("git", "merge-base", "--is-ancestor"):
            lower, upper = argv[3], argv[4]
            return Ok(Output(0 if lower == upper or (lower, upper) in ancestry else 1, ""))
        if key[:2] == ("git", "worktree"):
            return Ok(Output(0, worktrees))
        raise AssertionError(argv)

    return runner, calls


def ref(name: str, sha: str, *, origin: str | None = None, track: str = "", local: bool = True) -> str:
    rows = [f"refs/heads/{name}\t{sha}\torigin/{name}\t{track}"] if local else []
    if origin:
        rows.append(f"refs/remotes/origin/{name}\t{origin}\t\t")
    return "\n".join(rows) + "\n"


LINE = ref("sprint/f-1", "A", origin="A") + ref("sprint/f-2", "B", origin="B") + ref("sprint/f-3", "C", origin="C")
LINE_ANC = {("T", "A"), ("T", "B"), ("T", "C"), ("A", "B"), ("A", "C"), ("B", "C")}


def test_three_layer_line_with_worktree_paths():
    wt = "worktree /w/one\nHEAD A\nbranch refs/heads/sprint/f-1\n\nworktree /w/other\nbranch refs/heads/unrelated\n"
    runner, calls = fake(LINE + "refs/remotes/origin/HEAD\tX\t\t\n" + ref(TRUNK, "T", origin="T"), LINE_ANC, worktrees=wt)
    result = stack_layers.discover(TRUNK, "base", REPO, runner)
    assert [layer["branch"] for layer in result["layers"]] == ["sprint/f-1", "sprint/f-2", "sprint/f-3"]
    assert result["phase_first"] == "c1" and result["forks"] == [] and result["issues"] == []
    assert [layer["worktree"] for layer in result["layers"]] == ["/w/one", None, None]
    assert sum(c[1] == "for-each-ref" for c in calls) == 1
    assert stack_layers.render(result).splitlines()[0] == f"stack: 3 layers on {TRUNK} (git) · 0 issues"


def test_sibling_is_a_fork_not_forced_into_the_line():
    refs = ref("sprint/f-1", "A", origin="A") + ref("sprint/f-2", "B", origin="B") + ref("sprint/f-x", "X", origin="X")
    result = stack_layers.discover(TRUNK, "base", REPO, fake(refs, {("T", "A"), ("T", "B"), ("T", "X"), ("A", "B"), ("A", "X")})[0])
    assert [layer["branch"] for layer in result["layers"]] == ["sprint/f-1"]
    assert {f["branch"]: f["off"] for f in result["forks"]} == {"sprint/f-2": "sprint/f-1", "sprint/f-x": "sprint/f-1"}
    assert "  ^ sprint/f-x fork off sprint/f-1" in stack_layers.render(result)


def test_bottom_layer_behind_trunk_needs_rebase():
    result = stack_layers.discover(TRUNK, "base", REPO, fake(LINE, LINE_ANC - {("T", "A"), ("T", "B"), ("T", "C")})[0])
    assert result["issues"] == [f"sprint/f-1 needs rebase onto {TRUNK}"]
    assert f"  ! sprint/f-1 needs rebase onto {TRUNK}" in stack_layers.render(result)


def test_remote_states():
    refs = (ref("a", "A") + ref("b", "B2", origin="B", track="[ahead 2]") + ref("c", "C2", origin="C", track="[behind 1]")
            + ref("d", "D2", origin="D", track="[ahead 1, behind 3]") + ref("e", "", origin="E", local=False))
    found = stack_layers._candidates(TRUNK, "c1", REPO, fake(refs, set())[0])
    assert {k: v["remote"] for k, v in found.items()} == {
        "a": "local-only", "b": "ahead 2", "c": "behind 1", "d": "diverged", "e": "remote-only"}
    result = stack_layers.discover(TRUNK, "base", REPO, fake(ref("a", "A"), {("T", "A")})[0])
    assert result["issues"] == ["a not pushed"]


def test_no_own_commits_falls_back_to_trunk_head():
    runner, calls = fake(LINE, LINE_ANC, own="")
    assert stack_layers.discover(TRUNK, "base", REPO, runner)["phase_first"] == "T"
    assert ["--contains", "T"] == calls[2][2:4]
    runner, calls = fake(LINE, LINE_ANC)
    assert stack_layers.discover(TRUNK, None, REPO, runner)["phase_first"] == "T"
    assert not any(c[1] == "rev-list" for c in calls)


def test_git_failure_is_an_entry():
    failed = {"git": lambda argv: Err(CommandFailed("command_failed", tuple(argv), 128, "bad revision", "fix it"))}
    result = stack_layers.discover(TRUNK, "base", REPO, fake("", set(), extra=failed)[0])
    assert result["failure"] == {"source": "git rev-list", "error": "bad revision", "fix": "fix it"}
    assert "unavailable" in stack_layers.render(result)


LAYERS = [{"branch": "sprint/f-1"}, {"branch": "sprint/f-2"}]


def remote(url: str, gh):
    return {"git": lambda argv: Ok(Output(0, url + "\n")), "gh": gh}


def test_not_github_makes_no_gh_call():
    runner, calls = fake("", set(), extra=remote("git@gitlab.com:o/r.git", lambda argv: 1 / 0))
    assert stack_layers.github_prs(LAYERS, TRUNK, REPO, runner) == {"mode": "not-github"}
    assert [c[0] for c in calls] == ["git"]


def test_github_prs_checks_bases_in_one_call():
    pages = [[{"number": 1, "head": {"ref": "sprint/f-1"}, "base": {"ref": TRUNK}}],
             [{"number": 2, "head": {"ref": "sprint/f-2"}, "base": {"ref": TRUNK}}]]
    body = "".join(json.dumps(p) for p in pages)
    runner, calls = fake("", set(), extra=remote("https://github.com/o/r.git", lambda argv: Ok(Output(0, body))))
    result = stack_layers.github_prs(LAYERS, TRUNK, REPO, runner)
    assert result["layers"] == [
        {"branch": "sprint/f-1", "pr": 1, "base_ok": True, "want_base": TRUNK},
        {"branch": "sprint/f-2", "pr": 2, "base_ok": False, "want_base": "sprint/f-1"}]
    assert calls[1][-1] == "repos/o/r/pulls?state=open&per_page=100" and len(calls) == 2


def test_gh_failure_is_an_entry():
    gh = remote("git@github.com:o/r.git", lambda argv: Err(CommandFailed("command_failed", tuple(argv), 1, "HTTP 401", "login")))
    result = stack_layers.github_prs(LAYERS, TRUNK, REPO, fake("", set(), extra=gh)[0])
    assert result == {"mode": "github", "failure": {"source": "gh api", "error": "HTTP 401", "fix": "login"}}
