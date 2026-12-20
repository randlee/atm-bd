"""A phase's stack layers from git alone: the branches that contain the trunk and are not merged into it or into the
base branch, with their remote state; for a landed trunk, the merged layers and any phase work that never landed. No branch-name rules and no worktree scan; GitHub lives in its own collector."""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

from ..orchestration import command
from ..orchestration.command import Output
from . import Fail, Result, call

_FORMAT = "%(refname)%09%(objectname)%09%(upstream:short)%09%(upstream:track)"


def collect(
    trunk: str,
    base_branch: str,
    repo: Path,
    runner=command.run,
    timeout_s: float = 10,
    start: str | Callable[[], str | None] | None = None,
) -> Result:
    """Layers above `trunk` ordered by ancestry, forks, issues and worktree paths; a landed trunk has no layers.
    `start` is the commit the trunk was cut from (the phase-end beads' metadata.base_commit); given, the phase's own
    commits are start..trunk, so a phase cut from an earlier phase's unlanded trunk does not claim that phase's work.
    A callable `start` is called only for a landed trunk, after every read that does not need it."""

    def git(*args: str, fix: str = "fetch origin", ok: tuple[int, ...] = (0,)) -> Output:
        return call(runner, "git", ["git", *args], fix, f"git {args[0]}", cwd=repo, timeout_s=timeout_s, ok=ok)

    @cache
    def contains(upper: str, lower: str) -> bool:
        ancestor = git("merge-base", "--is-ancestor", lower, upper, fix="fetch origin so both commits exist", ok=(0, 1))
        return upper == lower or ancestor.code == 0

    def refs(*filters: str) -> dict[str, dict[str, str]]:
        out = git("for-each-ref", *filters, f"--format={_FORMAT}", "refs/heads", "refs/remotes/origin").stdout
        found: dict[str, dict[str, str]] = {}
        for row in out.splitlines():
            ref, sha, upstream, track = (row.split("\t") + ["", "", ""])[:4]
            if ref.startswith("refs/heads/"):
                found.setdefault(ref[11:], {}).update(local=sha, upstream=upstream, track=track)
            elif ref.startswith("refs/remotes/origin/") and ref != "refs/remotes/origin/HEAD":
                found.setdefault(ref[20:], {})["origin"] = sha
        for name in (trunk, trunk.removeprefix("origin/"), base_branch, base_branch.removeprefix("origin/")):
            found.pop(name, None)
        return found

    def row(name: str, ref: dict[str, str], remote: str) -> dict[str, Any]:
        return {"branch": name, "head": ref.get("local") or ref["origin"], "remote": remote}

    def listing(*args: str, fix: str = "fetch origin") -> list[str]:
        return git("rev-list", "--first-parent", *args, fix=fix).stdout.split()

    try:
        trunk_sha, base_sha = git(
            "rev-parse", trunk, base_branch, fix=f"fetch origin and check {trunk} and {base_branch} exist"
        ).stdout.split()
        merged: list[dict[str, Any]] = []
        landing = None
        if trunk_sha != base_sha and contains(base_sha, trunk_sha):
            landing = listing("--ancestry-path", f"{trunk_sha}..{base_sha}")[-1]
            first = trunk_sha
            if callable(start):
                start = start()
            if start:
                first = (listing(f"{start}..{trunk_sha}", fix=f"fetch origin and check {start} exists") or [trunk_sha])[
                    -1
                ]
            else:
                # Fallback: the last trunk first-parent commit before it reaches base's first-parent line.
                on_base = set(listing(landing))
                for sha in listing(trunk_sha):
                    if sha in on_base:
                        break
                    first = sha
            scope = ("--contains", first, "--no-contains", landing)
            merged = [row(n, r, "merged") for n, r in sorted(refs("--merged", trunk_sha, *scope).items())]
            raw = refs("--no-merged", trunk_sha, "--no-merged", base_sha, *scope)
        else:
            raw = refs("--contains", trunk, "--no-merged", trunk, "--no-merged", base_branch)
        found = {n: row(n, r, _remote(n, r, contains)) for n, r in raw.items()}
        names = sorted(found)
        below = {a: {b for b in names if b != a and contains(found[a]["head"], found[b]["head"])} for a in names}
        line = sorted(
            (a for a in names if all(b in below[a] or a in below[b] for b in names if b != a)),
            key=lambda a: len(below[a]),
        )
        forks = [
            found[a] | {"off": next((b for b in reversed(line) if b in below[a]), trunk)}
            for a in names
            if a not in line
        ]
        layers = [found[a] for a in line]
        if landing:
            issues = [f"{x['branch']} has phase commits that never landed" for x in layers + forks]
        else:
            issues = [f"{f['branch']} needs rebase onto {line[-1]} (fork off {f['off']})" for f in forks if line]
        issues += [f"{x['branch']} not pushed" for x in layers + forks if x["remote"] == "local-only"]
        paths: dict[str, str] = {}
        if found or merged:
            path = ""
            for entry in git("worktree", "list", "--porcelain", fix="run `git worktree prune`").stdout.splitlines():
                if entry.startswith("worktree "):
                    path = entry[9:]
                elif entry.startswith("branch refs/heads/"):
                    paths[entry[18:]] = path
        for x in layers + forks + merged:
            x["worktree"] = paths.get(x["branch"])
        state = {"trunk": trunk, "state": "landed" if landing else "open", "landing": landing}
        return Result("git", state | {"layers": layers, "forks": forks, "merged": merged, "issues": issues})
    except Fail as fail:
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
    issues = data["issues"]
    state = f"landed at {data['landing'][:8]}" if data["landing"] else "open"
    head = (
        f"stack: {len(data['layers'])} layers on {data['trunk']} ({state}, git) · {len(data['merged'])} merged"
        f" · {len(issues)} issue{'s' * (len(issues) != 1)}"
    )
    rows = [
        f"  {i} {x['branch']:<28} {x['remote']:<11} {x['worktree'] or '-'}" for i, x in enumerate(data["layers"], 1)
    ]
    rows += [f"  ^ {f['branch']:<28} {f['remote']:<11} fork off {f['off']}" for f in data["forks"]]
    rows += [f"  = {x['branch']:<28} merged      {x['worktree'] or '-'}" for x in data["merged"]]
    return "\n".join([head, *rows, *(f"  ! {issue}" for issue in issues)])
