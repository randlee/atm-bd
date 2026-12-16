import importlib.util
import shlex
import subprocess
from pathlib import Path

import pytest

SHARED = Path("/shared tools/atm-bd/bin/atm-bd")
SCRIPT = Path(__file__).resolve().parents[1] / "phase_start.py"
spec = importlib.util.spec_from_file_location("phase_start", SCRIPT)
assert spec is not None and spec.loader is not None
phase_start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase_start)


def setup_repo(tmp_path, profile_version="0.25.35"):
    repo = tmp_path / "repo with spaces"
    (repo / ".atm-bd").mkdir(parents=True)
    (repo / ".atm-bd/phase-c.toml").write_text('[plugin]\nprofile = "atm-bd-lite"\n')
    if profile_version is not None:
        (repo / ".atm-bd/installed.toml").write_text(
            f'[atm-bd.plugins.atm-bd-lite]\nversion = "{profile_version}"\n'
        )
    return repo


def runner(version):
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(
            args, 0, f"atm-bd {version}\n" if "--version" in args else "", ""
        )

    return run, calls


def test_current_tool_and_profile_start_without_override(tmp_path):
    repo = setup_repo(tmp_path)
    run, calls = runner("0.25.35")
    assert (
        phase_start.main(
            ["--phase", "c"],
            repo=repo,
            run=run,
            latest=lambda: "0.25.35",
            executable=SHARED,
        )
        == 0
    )
    assert calls[-1] == (
        [str(SHARED), "start", "--phase", "c"],
        {"cwd": repo, "check": False},
    )


@pytest.mark.parametrize(
    "tool,profile", [("0.25.34", "0.25.34"), ("0.25.35", "0.25.34"), ("0.25.35", None)]
)
def test_mismatch_refuses_before_start_with_versions_and_remedies(
    tmp_path, capsys, tool, profile
):
    repo = setup_repo(tmp_path, profile)
    executable = tmp_path / "tools/atm-bd/bin/atm-bd"
    executable.parent.mkdir(parents=True)
    executable.write_text("")
    (executable.parent.parent / "uv-receipt.toml").write_text(
        '[tool]\nrequirements = [{name="atm-bd"}]\n'
    )
    run, calls = runner(tool)
    assert (
        phase_start.main(
            ["--phase", "c"],
            repo=repo,
            run=run,
            latest=lambda: "0.25.35",
            executable=executable,
        )
        == 1
    )
    message = capsys.readouterr().err
    assert "PHASE_START_VERSION_MISMATCH" in message
    assert f"tool={tool}" in message and "PyPI=0.25.35" in message
    assert f"atm-bd-lite={profile or '<missing>'}" in message
    assert "uv tool upgrade atm-bd" in message
    assert (
        shlex.join([str(executable), "install", "atm-bd-lite", "--repo", str(repo)])
        in message
    )
    assert len(calls) == 1


def test_pinned_tool_reinstall_preserves_plugin_requirements(tmp_path, capsys):
    repo = setup_repo(tmp_path)
    executable = tmp_path / "tools/atm-bd/bin/atm-bd"
    executable.parent.mkdir(parents=True)
    executable.write_text("")
    (executable.parent.parent / "uv-receipt.toml").write_text(
        '[tool]\nrequirements = [{name="atm-bd",specifier="==0.25.34"}, '
        '{name="hexide-bd",specifier="==0.1.15"}]\n'
    )
    run, calls = runner("0.25.34")
    assert (
        phase_start.main(
            ["--phase", "c"],
            repo=repo,
            run=run,
            latest=lambda: "0.25.35",
            executable=executable,
        )
        == 1
    )
    message = capsys.readouterr().err
    assert "uv tool install --force atm-bd==0.25.35 --with hexide-bd==0.1.15" in message
    assert "uv tool upgrade atm-bd respects the existing constraint" in message
    assert len(calls) == 1


def test_override_is_not_accepted(tmp_path):
    run, calls = runner("0.25.34")
    with pytest.raises(SystemExit) as error:
        phase_start.main(
            ["--phase", "c", "--override"],
            repo=setup_repo(tmp_path),
            run=run,
            latest=lambda: "0.25.35",
            executable=SHARED,
        )
    assert error.value.code == 2 and not calls


def test_version_check_failure_refuses_without_start(tmp_path, capsys):
    repo = setup_repo(tmp_path)
    run, calls = runner("0.25.35")

    def unavailable():
        raise OSError("offline")

    assert (
        phase_start.main(
            ["--phase", "c"], repo=repo, run=run, latest=unavailable, executable=SHARED
        )
        == 1
    )
    assert "PHASE_START_CHECK_FAILED: offline" in capsys.readouterr().err
    assert len(calls) == 1


def test_uses_uv_shared_tool_for_version_and_start(tmp_path):
    repo = setup_repo(tmp_path)
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args == ["uv", "tool", "dir"]:
            return subprocess.CompletedProcess(args, 0, "/shared tools\n", "")
        if "--version" in args:
            return subprocess.CompletedProcess(args, 0, "atm-bd 0.25.35\n", "")
        return subprocess.CompletedProcess(args, 0, "", "")

    assert (
        phase_start.main(["--phase", "c"], repo=repo, run=run, latest=lambda: "0.25.35")
        == 0
    )
    assert calls == [
        ["uv", "tool", "dir"],
        [str(SHARED), "--version"],
        [str(SHARED), "start", "--phase", "c"],
    ]


@pytest.mark.parametrize(
    "kind,option", [("directory", "--with"), ("editable", "--with-editable")]
)
def test_pinned_tool_reinstall_preserves_local_plugin_sources(tmp_path, kind, option):
    executable = tmp_path / "atm-bd/bin/atm-bd"
    executable.parent.mkdir(parents=True)
    executable.write_text("")
    (executable.parent.parent / "uv-receipt.toml").write_text(
        f'[tool]\nrequirements = [{{name="atm-bd",specifier="==0.25.34"}}, '
        f'{{name="hexide-bd",{kind}="/tmp/plugin checkout"}}]\n'
    )
    assert shlex.split(phase_start.upgrade_command("0.25.35", executable)) == [
        "uv",
        "tool",
        "install",
        "--force",
        "atm-bd==0.25.35",
        option,
        "/tmp/plugin checkout",
    ]


def test_start_failure_is_propagated(tmp_path):
    repo = setup_repo(tmp_path)

    def run(args, **kwargs):
        return subprocess.CompletedProcess(
            args, 0 if "--version" in args else 7, "atm-bd 0.25.35\n", ""
        )

    assert (
        phase_start.main(
            ["--phase", "c"],
            repo=repo,
            run=run,
            latest=lambda: "0.25.35",
            executable=SHARED,
        )
        == 7
    )


@pytest.mark.parametrize("name", [".", "..", "../phase", "bad/name"])
def test_invalid_phase_is_rejected_before_reading_or_running(tmp_path, name):
    run, calls = runner("0.25.35")
    with pytest.raises(SystemExit) as error:
        phase_start.main(
            ["--phase", name],
            repo=setup_repo(tmp_path),
            run=run,
            latest=lambda: "0.25.35",
            executable=SHARED,
        )
    assert error.value.code == 2 and not calls


def test_pinned_tool_preserves_url_plugin(tmp_path):
    executable = tmp_path / "atm-bd/bin/atm-bd"
    executable.parent.mkdir(parents=True)
    executable.write_text("")
    (executable.parent.parent / "uv-receipt.toml").write_text(
        '[tool]\nrequirements = [{name="atm-bd",specifier="==0.25.34"}, '
        '{name="extra",url="https://example.invalid/extra.whl"}]\n'
    )
    assert shlex.split(phase_start.upgrade_command("0.25.35", executable)) == [
        "uv",
        "tool",
        "install",
        "--force",
        "atm-bd==0.25.35",
        "--with",
        "extra @ https://example.invalid/extra.whl",
    ]


def test_missing_uv_receipt_refuses_without_losing_plugin_information(tmp_path, capsys):
    repo = setup_repo(tmp_path)
    run, calls = runner("0.25.34")
    assert (
        phase_start.main(
            ["--phase", "c"],
            repo=repo,
            run=run,
            latest=lambda: "0.25.35",
            executable=SHARED,
        )
        == 1
    )
    message = capsys.readouterr().err
    assert "PHASE_START_CHECK_FAILED: missing uv receipt" in message
    assert "uv tool list --show-with --show-version-specifiers" in message
    assert len(calls) == 1


def test_latest_version_reads_pypi_json_without_real_network(monkeypatch):
    import io

    calls = []

    def open_url(url, *, timeout):
        calls.append((url, timeout))
        return io.BytesIO(b'{"info":{"version":"0.25.35"}}')

    monkeypatch.setattr(phase_start, "urlopen", open_url)
    assert phase_start.latest_version() == "0.25.35"
    assert calls == [(phase_start.PYPI, 10)]
