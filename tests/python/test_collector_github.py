import json
from pathlib import Path

from atm_bd.collectors import github
from atm_bd.orchestration.command import MISSING_PROGRAM_CODE, Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok

SSH = "git@github.com:o/r.git\n"


def pr(head, base, number):
    return {"head": {"ref": head}, "base": {"ref": base}, "number": number, "html_url": f"u/{number}"}


def fake(origin, gh):
    calls = []

    def runner(argv, fix, **_):
        calls.append(argv)
        return Ok(Output(0, origin)) if argv[0] == "git" else gh
    return runner, calls


def collect(origin, gh, layers=("a", "b")):
    runner, calls = fake(origin, gh)
    return github.collect("origin/develop", list(layers), Path("."), runner=runner), calls


def pages(*pulls):
    return Ok(Output(0, "".join(json.dumps(list(p)) for p in pulls)))


def test_not_github_https_and_other_host():
    for origin in ("https://gitlab.com/o/r.git\n", "https://example.org/github/r\n"):
        result, calls = collect(origin, None)
        assert result.data == {"mode": "not-github"} and result.failure is None and len(calls) == 1


def test_present_missing_and_wrong_base_with_pagination():
    result, calls = collect("https://github.com/o/r\n", pages([pr("a", "develop", 1)], [pr("b", "x", 2)]), ("a", "b", "c"))
    assert calls[1] == ["gh", "api", "--paginate", "repos/o/r/pulls?state=open&per_page=100"]
    assert result.data["prs"]["a"] == {"number": 1, "url": "u/1", "base": "develop", "base_ok": True}
    assert result.data["prs"]["b"]["base_ok"] is False
    assert result.data["issues"] == ["b: PR #2 base is x; run gh pr edit 2 --base a",
                                     "c: no open PR; run gh pr create --head c --base b"]
    assert "#2 b -> x (wrong base)" in github.render(result.data)


def test_gh_not_installed():
    result, _ = collect(SSH, Err(CommandFailed("command_failed", ("gh",), MISSING_PROGRAM_CODE, "No such file", "f")))
    assert result.failure.fix == "install gh (https://cli.github.com), then rerun"


def test_gh_unauthenticated():
    gh = Err(CommandFailed("command_failed", ("gh",), 4, "gh auth login required", "f"))
    result, _ = collect(SSH, gh)
    assert result.data is None and result.failure.fix == "run gh auth login, then rerun"
