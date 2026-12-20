"""A phase's stack layers from git alone: the branches that contain the trunk and are not merged into it or into the
base branch, with their remote state. No branch-name rules and no worktree scan; GitHub lives in its own collector."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..orchestration import command
from ..orchestration.result import Err
from . import Failure, Result

_FORMAT = "%(refname)%09%(objectname)%09%(upstream:short)%09%(upstream:track)"


class _Fail(Exception):
    def __init__(self, failure: Failure) -> None:
        super().__init__(failure.error)
        self.failure = failure


def collect(trunk: str, base_branch: str, repo: Path, runner=command.run, timeout_s: int = 10) -> Result:
    """Layers above `trunk` ordered by ancestry, forks, issues and worktree paths; a landed trunk has no layers."""

    def git(*args: str, fix: str, ok_codes: tuple[int, ...] = (0,)) -> tuple[int, str]:
        result = runner(["git", *args], fix, cwd=repo, timeout_s=timeout_s, ok_codes=ok_codes)
        if isinstance(result, Err):
            e = result.error
            detail = getattr(e, "stderr", "") or f"timed out after {getattr(e, 'seconds', timeout_s)}s"
            raise _Fail(Failure("git", f"git {args[0]}: {detail}", e.fix))
        return result.value.code, result.value.stdout

    seen: dict[tuple[str, str], bool] = {}

    def contains(upper: str, lower: str) -> bool:
        if upper != lower and (upper, lower) not in seen:
            seen[upper, lower] = git("merge-base", "--is-ancestor", lower, upper, fix="fetch origin so both commits exist",
                                     ok_codes=(0, 1))[0] == 0
        return upper == lower or seen[upper, lower]

    try:
        trunk_sha, base_sha = git("rev-parse", trunk, base_branch,
                                  fix=f"fetch origin and check {trunk} and {base_branch} exist")[1].split()
        if trunk_sha != base_sha and contains(base_sha, trunk_sha):
            return Result("git", {"trunk": trunk, "state": "landed", "layers": [], "forks": [], "issues": []})
        out = git("for-each-ref", "--contains", trunk, "--no-merged", trunk, "--no-merged", base_branch,
                  f"--format={_FORMAT}", "refs/heads", "refs/remotes/origin", fix="fetch origin and retry")[1]
        refs: dict[str, dict[str, str]] = {}
        for row in out.splitlines():
            ref, sha, upstream, track = (row.split("\t") + ["", "", ""])[:4]
            if ref.startswith("refs/heads/"):
                refs.setdefault(ref[11:], {}).update(local=sha, upstream=upstream, track=track)
            elif ref.startswith("refs/remotes/origin/") and ref != "refs/remotes/origin/HEAD":
                refs.setdefault(ref[20:], {})["origin"] = sha
        for name in (trunk, base_branch, base_branch.removeprefix("origin/")):
            refs.pop(name, None)
        found = {name: {"branch": name, "head": r.get("local") or r["origin"], "remote": _remote(name, r, contains)}
                 for name, r in refs.items()}

        names = sorted(found)
        below = {a: {b for b in names if b != a and contains(found[a]["head"], found[b]["head"])} for a in names}
        line = sorted((a for a in names if all(b in below[a] or a in below[b] for b in names if b != a)),
                      key=lambda a: len(below[a]))
        forks = [found[a] | {"off": next((b for b in reversed(line) if b in below[a]), trunk)}
                 for a in names if a not in line]
        layers = [found[a] for a in line]
        issues = [f"{f['branch']} needs rebase onto {line[-1]} (fork off {f['off']})" for f in forks if line]
        issues += [f"{x['branch']} not pushed" for x in layers + forks if x["remote"] == "local-only"]
        paths: dict[str, str] = {}
        if found:
            path = ""
            for row in git("worktree", "list", "--porcelain", fix="run `git worktree prune`")[1].splitlines():
                if row.startswith("worktree "):
                    path = row[9:]
                elif row.startswith("branch refs/heads/") and row[18:] in found:
                    paths[row[18:]] = path
        for x in layers + forks:
            x["worktree"] = paths.get(x["branch"])
        return Result("git", {"trunk": trunk, "state": "open", "layers": layers, "forks": forks, "issues": issues})
    except _Fail as fail:
        return Result("git", failure=fail.failure)


def _remote(name: str, r: dict[str, str], contains) -> str:
    local, origin = r.get("local"), r.get("origin")
    if origin is None or local is None:
        return "remote-only" if local is None else "local-only"
    if local == origin:
        return "pushed"
    if r.get("upstream") == f"origin/{name}":
        ahead, behind = (re.search(rf"{word} (\d+)", r.get("track", "")) for word in ("ahead", "behind"))
    else:
        ahead, behind = contains(local, origin), contains(origin, local)
    if bool(ahead) == bool(behind):
        return "diverged"
    match = ahead or behind
    return f"{'ahead' if ahead else 'behind'}{f' {match.group(1)}' if isinstance(match, re.Match) else ''}"


def render(data: dict[str, Any]) -> str:
    if data["state"] == "landed":
        return f"stack: {data['trunk']} landed (git) · 0 layers"
    issues = data["issues"]
    head = f"stack: {len(data['layers'])} layers on {data['trunk']} (git) · {len(issues)} issue{'s' * (len(issues) != 1)}"
    rows = [f"  {i} {x['branch']:<28} {x['remote']:<11} {x['worktree'] or '-'}" for i, x in enumerate(data["layers"], 1)]
    rows += [f"  ^ {f['branch']:<28} {f['remote']:<11} fork off {f['off']}" for f in data["forks"]]
    return "\n".join([head, *rows, *(f"  ! {issue}" for issue in issues)])
