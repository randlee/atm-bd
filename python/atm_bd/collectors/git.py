"""A phase's stack layers from git alone: the branches that contain the trunk and are not merged into it or into the
base branch, and whether each is pushed; for a landed trunk, the merged layers and any phase work that never landed. No branch-name rules and no worktree scan; GitHub lives in its own collector."""

from __future__ import annotations

from pathlib import Path

from .. import command
from ..command import Err
from . import Result, failed

_REFS = (
    "--format=%(refname)%09%(objectname)%09%(upstream:short)%09%(upstream:track)",
    "refs/heads",
    "refs/remotes/origin",
)
_Fail = type("_Fail", (Exception,), {})


def collect(
    trunk: str, base_branch: str, repo: Path, runner=command.run_result, timeout_s: int = 10, start: str | None = None
) -> Result:
    """{state, landing, layers, merged, issues}: layers above `trunk` ordered by ancestry; a landed trunk has none.
    `start` is the commit the trunk was cut from (the phase-end beads' metadata.base_commit); given, the phase's own
    commits are start..trunk, so a phase cut from an earlier phase's unlanded trunk does not claim that phase's work."""

    def git(*args: str, fix: str, ok_codes: tuple[int, ...] = (0,)) -> tuple[int, str]:
        result = runner(["git", *args], fix, cwd=repo, timeout_s=timeout_s, ok_codes=ok_codes)
        if isinstance(result, Err):
            raise _Fail(failed("git", f"git {args[0]}", result.error, result.error.fix, timeout_s))
        return result.value.code, result.value.stdout

    seen: dict[tuple[str, str], bool] = {}

    def contains(upper: str, lower: str) -> bool:
        if upper != lower and (upper, lower) not in seen:
            fix = "fetch origin so both commits exist"
            seen[upper, lower] = git("merge-base", "--is-ancestor", lower, upper, fix=fix, ok_codes=(0, 1))[0] == 0
        return upper == lower or seen[upper, lower]

    def refs(*filters: str) -> dict[str, dict[str, str]]:
        out = git("for-each-ref", *filters, *_REFS, fix="fetch origin and retry")[1]
        found: dict[str, dict[str, str]] = {}
        for row in out.splitlines():
            ref, sha = (row.split("\t") + [""])[:2]
            if ref.startswith("refs/heads/"):
                found.setdefault(ref[11:], {})["local"] = sha
            elif ref.startswith("refs/remotes/origin/") and ref != "refs/remotes/origin/HEAD":
                found.setdefault(ref[20:], {})["origin"] = sha
        for name in (trunk, trunk.removeprefix("origin/"), base_branch, base_branch.removeprefix("origin/")):
            found.pop(name, None)
        return found

    try:
        fix = f"fetch origin and check {trunk} and {base_branch} exist"
        trunk_sha, base_sha = git("rev-parse", trunk, base_branch, fix=fix)[1].split()
        merged: list[dict[str, str]] = []
        landing = None
        if trunk_sha != base_sha and contains(base_sha, trunk_sha):
            path = f"{trunk_sha}..{base_sha}"
            landing = git("rev-list", "--first-parent", "--ancestry-path", path, fix="fetch origin")[1].split()[-1]
            first = trunk_sha
            if start:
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
            merged = [{"branch": n} for n in sorted(refs("--merged", trunk_sha, *scope))]
            raw = refs("--no-merged", trunk_sha, "--no-merged", base_sha, *scope)
        else:
            raw = refs("--contains", trunk, "--no-merged", trunk, "--no-merged", base_branch)
        head = {name: r.get("local") or r["origin"] for name, r in raw.items()}
        names = sorted(head)
        below = {a: {b for b in names if b != a and contains(head[a], head[b])} for a in names}
        line = [a for a in names if all(b in below[a] or a in below[b] for b in names if b != a)]
        line.sort(key=lambda a: len(below[a]))
        forks = {a: next((b for b in reversed(line) if b in below[a]), trunk) for a in names if a not in line}
        if landing:
            issues = [f"{x} has phase commits that never landed" for x in [*line, *forks]]
        else:
            issues = [f"{f} needs rebase onto {line[-1]} (fork off {off})" for f, off in forks.items() if line]
        issues += [f"{x} not pushed" for x in [*line, *forks] if "origin" not in raw[x]]
        layers = [{"branch": a, "head": head[a]} for a in line]
        data = {"state": "landed" if landing else "open", "landing": landing, "layers": layers, "merged": merged}
        return Result("git", data | {"issues": issues})
    except _Fail as fail:
        return Result("git", failure=fail.args[0])
