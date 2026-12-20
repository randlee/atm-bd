"""A phase's stack layers from git alone: no branch-name rules, no worktree scan; GitHub PRs as an optional enrichment."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import command
from .result import Err

_FORMAT = "%(refname)%09%(objectname)%09%(upstream:short)%09%(upstream:track)"


class _Fail(Exception):
    def __init__(self, source: str, error: str, fix: str) -> None:
        super().__init__(error)
        self.entry = {"source": source, "error": error, "fix": fix}


def _run(runner, argv: list[str], fix: str, repo: Path, ok_codes: tuple[int, ...] = (0,)) -> tuple[int, str]:
    result = runner(argv, fix, cwd=repo, ok_codes=ok_codes)
    if isinstance(result, Err):
        error = result.error
        raise _Fail(" ".join(argv[:2]), getattr(error, "stderr", None) or f"timed out after {getattr(error, 'seconds', '?')}s", error.fix)
    return result.value.code, result.value.stdout


def _remote(local: str | None, origin: str | None, upstream: str, track: str, name: str) -> str:
    if origin is None:
        return "local-only"
    if local is None:
        return "remote-only"
    if local == origin:
        return "pushed"
    if upstream == f"origin/{name}":
        ahead, behind = (re.search(rf"{word} (\d+)", track) for word in ("ahead", "behind"))
        if ahead and behind:
            return "diverged"
        if ahead or behind:
            return f"ahead {ahead.group(1)}" if ahead else f"behind {behind.group(1)}"
    return "diverged"


def _candidates(trunk: str, first: str, repo: Path, runner) -> dict[str, dict[str, Any]]:
    _, out = _run(runner, ["git", "for-each-ref", "--contains", first, "--no-merged", trunk, f"--format={_FORMAT}",
                           "refs/heads", "refs/remotes/origin"], "fetch origin and check the phase trunk exists", repo)
    refs: dict[str, dict[str, str]] = {}
    for line in out.splitlines():
        ref, sha, upstream, track = (line.split("\t") + ["", "", ""])[:4]
        if ref.startswith("refs/heads/"):
            refs.setdefault(ref[11:], {}).update(local=sha, upstream=upstream, track=track)
        elif ref.startswith("refs/remotes/origin/") and ref != "refs/remotes/origin/HEAD":
            refs.setdefault(ref[20:], {})["origin"] = sha
    refs.pop(trunk, None)
    return {name: {"branch": name, "head": r.get("local") or r["origin"],
                   "remote": _remote(r.get("local"), r.get("origin"), r.get("upstream", ""), r.get("track", ""), name)}
            for name, r in refs.items()}


def discover(trunk: str, base: str | None, repo: Path, runner=command.run) -> dict[str, Any]:
    """The layers above `trunk` that contain its first own commit after `base`, ordered by ancestry, with issues."""
    try:
        first = ""
        if base:
            first = (_run(runner, ["git", "rev-list", "--first-parent", "--reverse", f"{base}..{trunk}"],
                          "record the phase base commit", repo)[1].splitlines() or [""])[0]
        trunk_head = _run(runner, ["git", "rev-parse", trunk], f"create or fetch {trunk}", repo)[1].strip()
        first = first or trunk_head
        found = _candidates(trunk, first, repo, runner)

        seen: dict[tuple[str, str], bool] = {}

        def contains(upper: str, lower: str) -> bool:
            if upper != lower and (upper, lower) not in seen:
                argv = ["git", "merge-base", "--is-ancestor", lower, upper]
                seen[upper, lower] = _run(runner, argv, "check both commits exist", repo, (0, 1))[0] == 0
            return upper == lower or seen[upper, lower]

        names = sorted(found)
        below = {a: {b for b in names if b != a and contains(found[a]["head"], found[b]["head"])} for a in names}
        line = [a for a in names if all(b in below[a] or a in below[b] for b in names if b != a)]
        line.sort(key=lambda a: len(below[a]))
        forks = [{"branch": a, "head": found[a]["head"], "off": next((b for b in reversed(line) if b in below[a]), trunk)}
                 for a in names if a not in line]
        layers = [found[a] for a in line]
        issues = []
        if layers and not contains(layers[0]["head"], trunk_head):
            issues.append(f"{layers[0]['branch']} needs rebase onto {trunk}")
        issues += [f"{f['branch']} needs rebase onto {line[-1]} (fork off {f['off']})" for f in forks if line]
        issues += [f"{layer['branch']} not pushed" for layer in layers if layer["remote"] == "local-only"]
        paths: dict[str, str] = {}
        if found:
            path = ""
            for row in _run(runner, ["git", "worktree", "list", "--porcelain"], "repair the worktree list", repo)[1].splitlines():
                if row.startswith("worktree "):
                    path = row[9:]
                elif row.startswith("branch refs/heads/") and row[18:] in found:
                    paths[row[18:]] = path
        for layer in layers:
            layer["worktree"] = paths.get(layer["branch"])
        return {"trunk": trunk, "phase_first": first, "layers": layers, "forks": forks, "issues": issues}
    except _Fail as fail:
        return {"trunk": trunk, "failure": fail.entry}


def github_prs(layers: list[dict[str, Any]], trunk: str, repo: Path, runner=command.run) -> dict[str, Any]:
    """Per layer: is there an open PR, and is its base the layer below (trunk for the bottom). One `gh api` call."""
    try:
        url = _run(runner, ["git", "remote", "get-url", "origin"], "add an origin remote", repo)[1].strip()
        match = re.search(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?$", url)
        if not match:
            return {"mode": "not-github"}
        _, out = _run(runner, ["gh", "api", "--paginate", f"repos/{match[1]}/{match[2]}/pulls?state=open&per_page=100"],
                      "run `gh auth login`", repo)
        try:
            pulls = {p["head"]["ref"]: p for p in json.loads(out.replace("][", ","))}
        except (ValueError, KeyError, TypeError) as error:
            raise _Fail("gh api", f"unreadable pulls: {error}", "retry; check `gh api` output") from error
        rows, lower = [], trunk
        for layer in layers:
            pr = pulls.get(layer["branch"])
            rows.append({"branch": layer["branch"], "pr": pr and pr["number"],
                         "base_ok": bool(pr) and pr["base"]["ref"] == lower, "want_base": lower})
            lower = layer["branch"]
        return {"mode": "github", "layers": rows}
    except _Fail as fail:
        return {"mode": "github", "failure": fail.entry}


def render(result: dict[str, Any]) -> str:
    if "failure" in result:
        f = result["failure"]
        return f"stack: {result['trunk']} unavailable: {f['source']}: {f['error']} (fix: {f['fix']})"
    issues = result["issues"]
    head = f"stack: {len(result['layers'])} layers on {result['trunk']} (git) · {len(issues)} issue{'s' * (len(issues) != 1)}"
    rows = [f"  {i} {layer['branch']:<28} {layer['remote']:<11} {layer['worktree'] or '-'}"
            for i, layer in enumerate(result["layers"], 1)]
    rows += [f"  ^ {f['branch']} fork off {f['off']}" for f in result["forks"]]
    return "\n".join([head, *rows, *(f"  ! {issue}" for issue in issues)])
