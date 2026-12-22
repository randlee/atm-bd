"""GitHub collector: per given layer (bottom to top), its open PR and whether the PR's base is the layer below."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .. import command
from ..command import CommandFailed, Err
from . import Failure, Result, failed

SOURCE = "github"
_ORIGIN = re.compile(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?/?$")


def collect(trunk: str, layers: list[str], repo: Path, runner=command.run_result, timeout_s: int = 20) -> Result:
    origin = runner(
        ["git", "remote", "get-url", "origin"], "add an origin remote, then rerun", cwd=repo, timeout_s=timeout_s
    )
    match = None if isinstance(origin, Err) else _ORIGIN.search(origin.value.stdout.strip())
    if not match:
        return Result(SOURCE, {"mode": "not-github"})
    argv = ["gh", "api", "--paginate", f"repos/{match[1]}/{match[2]}/pulls?state=open&per_page=100"]
    out = runner(argv, "check gh api output, then rerun", cwd=repo, timeout_s=timeout_s)
    if isinstance(out, Err):
        text = out.error.stderr if isinstance(out.error, CommandFailed) else ""
        fix = (
            "install gh (https://cli.github.com), then rerun"
            if getattr(out.error, "code", None) == command.MISSING_PROGRAM_CODE
            else "run gh auth login, then rerun"
            if "auth" in text.lower() or "login" in text.lower()
            else "check the network connection to github.com, then rerun"
            if not text
            else out.error.fix
        )
        return Result(SOURCE, failure=failed(SOURCE, "gh api", out.error, fix, timeout_s))
    try:
        pulls = {p["head"]["ref"]: p for p in json.loads(out.value.stdout.replace("][", ","))}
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
