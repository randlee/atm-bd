"""GitHub collector: per given layer (bottom to top), its open PR and whether the PR's base is the layer below."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from ..orchestration import command
from . import Fail, Failure, Result, call

SOURCE = "github"
_ORIGIN = re.compile(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?/?$")


def _fix(done: command.Output | None) -> str:
    done = done or command.Output(None, "")
    text = done.stderr.lower()
    if done.code == command.MISSING_PROGRAM_CODE:
        return "install gh (https://cli.github.com), then rerun"
    return "run gh auth login, then rerun" if "auth" in text or "login" in text else "check the network, then rerun"


def collect(trunk: str, layers: list[str], repo: Path, runner=command.run, timeout_s: int = 20) -> Result:
    options = {"cwd": repo, "timeout_s": timeout_s}
    try:
        origin = call(runner, SOURCE, ["git", "remote", "get-url", "origin"], "add an origin remote", **options)
    except Fail:
        origin = None
    match = origin and _ORIGIN.search(origin.stdout.strip())
    if not match:
        return Result(SOURCE, {"mode": "not-github"})
    argv = ["gh", "api", "--paginate", f"repos/{match[1]}/{match[2]}/pulls?state=open&per_page=100"]
    try:
        out = call(runner, SOURCE, argv, "check gh api output, then rerun", "gh api", **options)
        pulls = {p["head"]["ref"]: p for p in json.loads(out.stdout.replace("][", ","))}
    except Fail as fail:
        return Result(SOURCE, failure=replace(fail.failure, fix=_fix(fail.done)))
    except (ValueError, KeyError, TypeError) as error:
        return Result(
            SOURCE, failure=Failure(SOURCE, f"unreadable gh api pulls: {error}", "rerun; check gh api output")
        )
    prs, issues, lower = {}, [], trunk.removeprefix("origin/")  # PR bases name the branch, not the ref
    for branch in layers:
        pr = pulls.get(branch)
        if pr is None:
            issues.append(f"{branch}: no open PR; run gh pr create --head {branch} --base {lower}")
        else:
            base = pr["base"]["ref"]
            prs[branch] = {"number": pr["number"], "url": pr["html_url"], "base": base, "base_ok": base == lower}
            if base != lower:
                issues.append(
                    f"{branch}: PR #{pr['number']} base is {base}; run gh pr edit {pr['number']} --base {lower}"
                )
        lower = branch
    return Result(SOURCE, {"mode": "github", "prs": prs, "issues": issues})


def render(data: dict) -> str:
    if data["mode"] != "github":
        return "github: not a github.com origin"
    rows = [
        f"  #{pr['number']} {branch} -> {pr['base']}{'' if pr['base_ok'] else ' (wrong base)'}"
        for branch, pr in data["prs"].items()
    ]
    return "\n".join(
        [
            f"github: {len(data['prs'])} PRs · {len(data['issues'])} issues",
            *rows,
            *(f"  ! {issue}" for issue in data["issues"]),
        ]
    )
