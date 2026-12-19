"""Shared fixtures for the wheel tests: the requests ATM sends a hook, and the crate paths."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

CRATE = Path(__file__).resolve().parents[2]

SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    """No test, or subprocess it starts, reads or writes the real HOME and its global session hooks."""
    monkeypatch.setenv("HOME", str(tmp_path_factory.mktemp("home")))


def request_json(hook: str, report: str = "", op: dict[str, str] | None = None, to: str | None = None) -> str:
    """ATM's hook stdin for `hook`, shaped like the Rust tests' `close_request` fixture."""
    return json.dumps(
        {
            "schema_version": "1.0.0",
            "hook": hook,
            "team": "t",
            "phase": "bo",
            "caller": {"identity": "qa", "team": "t", "host": None},
            "custom": {},
            "request": {
                "home_dir": "/h",
                "current_dir": "/r",
                "caller_identity": "qa",
                "caller_team": "t",
                "to": None if to is None else {"agent": to},
                "message_source": {"Inline": report},
                "requires_ack": False,
                "task_id": "bo-3",
                "task_op": op,
                "dry_run": False,
            },
        }
    )


def pass_report() -> str:
    return f'done\n```json\n{{"verdict": "PASS", "sha": "{SHA}"}}\n```\n'


def install_sc_gh_stack(repo: Path) -> None:
    """Stand in for synaptic-canvas's sc-gh-stack install: the two SKILL.md files atm-bd-lite requires."""
    for name in ("sc-gh-stack", "sc-gh-stack-view"):
        (repo / ".claude" / "skills" / name).mkdir(parents=True)
        (repo / ".claude" / "skills" / name / "SKILL.md").write_text(f"name: {name}\n", encoding="utf-8")
    reference = repo / ".claude/skills/sc-gh-stack/references/recipe-link.md"
    reference.parent.mkdir()
    reference.write_text("Recipe link reference.\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def local_version_environment_for_legacy_cli_fixtures(request, monkeypatch):
    """Keep unrelated CLI tests local; version selection is tested in test_venvs."""
    if request.path.name in {
        "test_cli.py",
        "test_core_profile.py",
        "test_install.py",
        "test_install_layout.py",
        "test_marketplace.py",
    }:
        import sys
        from types import SimpleNamespace

        from atm_bd import venvs

        monkeypatch.setattr(
            venvs,
            "distribution",
            lambda name: SimpleNamespace(metadata={"Name": name}, version="1.0" if name == "demo" else "0.25.20"),
        )
        monkeypatch.setattr(venvs, "ensure", lambda dist, version, **_kwargs: Path(sys.prefix) / "bin/python")
        monkeypatch.setattr(venvs, "floor_warning", lambda *_: None)


@pytest.fixture(autouse=True)
def local_phase_environment_for_legacy_cli_fixtures(request, monkeypatch):
    if request.path.name not in {"test_cli.py", "test_cancel_override.py", "test_core_profile.py"}:
        return
    import runpy
    import sys

    from atm_bd import venvs

    helper = Path(venvs.__file__).parent / "skills/atm-beads/scripts/profile-python.py"
    run_path = runpy.run_path
    monkeypatch.setattr(
        runpy,
        "run_path",
        lambda path, *args, **kwargs: (
            {"selected": lambda *_: Path(sys.prefix) / "bin/python"}
            if Path(path) == helper
            else run_path(path, *args, **kwargs)
        ),
    )


@pytest.fixture(autouse=True)
def source_profile_assets_for_install_tests(request, monkeypatch, tmp_path):
    """Assemble the lite wheel's declared asset layout for source-tree tests."""
    if request.path.name not in {"test_install.py", "test_cli.py", "test_venvs.py", "test_surface.py"}:
        return
    import shutil

    from atm_bd import plugins

    source = CRATE.parents[1] / "plugins" / "atm-bd-lite"
    assets = tmp_path / "atm-bd-lite-assets"
    assets.mkdir()
    shutil.copy2(source / "roles.toml", assets / "roles.toml")
    version = re.search(r"(?m)^version:\s*([^\s]+)", (source / "SKILL.md").read_text()).group(1)
    profile = (source / "profile.toml").read_text()
    profile = re.sub(r"(?m)^(name = [^\n]+\n)", rf'\1version = "{version}"\n', profile)
    (assets / "profile.toml").write_text(profile)
    for name in ("roles", "formulas", "templates"):
        shutil.copytree(source / name, assets / name)
    skill = assets / "skills/atm-bd-lite"
    skill.mkdir(parents=True)
    for name in ("SKILL.md", "README.md", "GRAPH.md", "policy.toml"):
        shutil.copy2(source / name, skill / name)
    (skill / "profile.toml").write_text(profile)
    for name in ("scripts", "resources"):
        shutil.copytree(source / name, skill / name)
    registry = plugins.registry()
    monkeypatch.setattr(plugins, "registry", lambda: {**registry, "atm-bd-lite": assets})
