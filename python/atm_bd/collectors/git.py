"""A phase's stack layers from git alone: the branches that contain the trunk and are not merged into it or into the
base branch, with their remote state; for a landed trunk, the merged layers and any phase work that never landed. No branch-name rules and no worktree scan; GitHub lives in its own collector."""

from __future__ import annotations

import re
from collections.abc import Callable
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


def collect(
    trunk: str,
    base_branch: str,
    repo: Path,
    runner=command.run,
    timeout_s: int = 10,
    start: str | Callable[[], str | None] | None = None,
) -> Result:
    """Layers above `trunk` ordered by ancestry, forks, issues and worktree paths; a landed trunk has no layers.
    `start` is the commit the trunk was cut from (the phase-end beads' metadata.base_commit); given, the phase's own
    commits are start..trunk, so a phase cut from an earlier phase's unlanded trunk does not claim that phase's work.
    A callable `start` is called only for a landed trunk: queues passes bd's rows lazily, so git never waits on bd
    (Rand 2026-12-20) except for the one read that needs the start commit. A callable that returns None means the
    start is unknown (bd unavailable): the landing check is skipped so no other phase's branches are claimed, and
    only the branches based on the trunk are listed (state "unknown"); "" keeps the ancestry fallback."""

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
            seen[upper, lower] = (
                git(
                    "merge-base",
                    "--is-ancestor",
                    lower,
                    upper,
                    fix="fetch origin so both commits exist",
                    ok_codes=(0, 1),
                )[0]
                == 0
            )
        return upper == lower or seen[upper, lower]

    def refs(*filters: str) -> dict[str, dict[str, str]]:
        out = git(
            "for-each-ref",
            *filters,
            f"--format={_FORMAT}",
            "refs/heads",
            "refs/remotes/origin",
            fix="fetch origin and retry",
        )[1]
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

    try:
        trunk_sha, base_sha = git(
            "rev-parse", trunk, base_branch, fix=f"fetch origin and check {trunk} and {base_branch} exist"
        )[1].split()
        merged: list[dict[str, Any]] = []
        landing, unknown = None, False
        if trunk_sha != base_sha and contains(base_sha, trunk_sha) and callable(start):
            start = start()
            unknown = start is None
        if unknown:  # branches on the trunk that do not carry its landing on base: no merged/unlanded verdicts
            landed_at = git(
                "rev-list", "--first-parent", "--ancestry-path", f"{trunk_sha}..{base_sha}", fix="fetch origin"
            )[1].split()[-1]
            raw = refs("--contains", trunk_sha, "--no-contains", landed_at, "--no-merged", trunk_sha)
        elif trunk_sha != base_sha and contains(base_sha, trunk_sha):
            landing = git(
                "rev-list", "--first-parent", "--ancestry-path", f"{trunk_sha}..{base_sha}", fix="fetch origin"
            )[1].split()[-1]
            first = trunk_sha
            if isinstance(start, str) and start:
                own = git(
                    "rev-list", "--first-parent", f"{start}..{trunk_sha}", fix=f"fetch origin and check {start} exists"
                )
                first = (own[1].split() or [trunk_sha])[-1]
            else:
                # Fallback: the last trunk first-parent commit before it reaches base's first-parent line.
                on_base = set(git("rev-list", "--first-parent", landing, fix="fetch origin")[1].split())
                for sha in git("rev-list", "--first-parent", trunk_sha, fix="fetch origin")[1].split():
                    if sha in on_base:
                        break
                    first = sha
            scope = ("--contains", first, "--no-contains", landing)
            merged = [
                {"branch": n, "head": r.get("local") or r["origin"], "remote": "merged"}
                for n, r in sorted(refs("--merged", trunk_sha, *scope).items())
            ]
            raw = refs("--no-merged", trunk_sha, "--no-merged", base_sha, *scope)
        else:
            raw = refs("--contains", trunk, "--no-merged", trunk, "--no-merged", base_branch)
        found: dict[str, dict[str, Any]] = {
            name: {"branch": name, "head": r.get("local") or r["origin"], "remote": _remote(name, r, contains)}
            for name, r in raw.items()
        }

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
        if unknown:
            issues = []
        elif landing:
            issues = [f"{x['branch']} has phase commits that never landed" for x in layers + forks]
        else:
            issues = [f"{f['branch']} needs rebase onto {line[-1]} (fork off {f['off']})" for f in forks if line]
        issues += [f"{x['branch']} not pushed" for x in layers + forks if x["remote"] == "local-only"]
        paths: dict[str, str] = {}
        if found or merged:
            path = ""
            for row in git("worktree", "list", "--porcelain", fix="run `git worktree prune`")[1].splitlines():
                if row.startswith("worktree "):
                    path = row[9:]
                elif row.startswith("branch refs/heads/"):
                    paths[row[18:]] = path
        for x in layers + forks + merged:
            x["worktree"] = paths.get(x["branch"])
        return Result(
            "git",
            {
                "trunk": trunk,
                "state": "unknown" if unknown else "landed" if landing else "open",
                "landing": landing,
                "layers": layers,
                "forks": forks,
                "merged": merged,
                "issues": issues,
            },
        )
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
    issues = data["issues"]
    if data["state"] == "unknown":
        rows = [
            f"  {i} {x['branch']:<28} {x['remote']:<11} {x['worktree'] or '-'}"
            for i, x in enumerate(data["layers"] + data["forks"], 1)
        ]
        return "\n".join(
            [
                "stack: phase start unknown (bd unavailable); layers listed without landing check",
                *rows,
                *(f"  ! {issue}" for issue in issues),
            ]
        )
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
