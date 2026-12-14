"""Shared fixtures for the wheel tests: the requests ATM sends a hook, and the crate paths."""

from __future__ import annotations

import json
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
def report_version_for_unrelated_repository_tests(request, monkeypatch):
    """Legacy repository fixtures do not model the report-version input."""
    if request.path.name in {
        "test_cli.py",
        "test_core_profile.py",
        "test_install.py",
        "test_install_determinism.py",
        "test_install_layout.py",
        "test_marketplace.py",
        "test_profile_install_upgrade.py",
        "test_repo_config_roles.py",
        "test_transaction_compiler.py",
    }:
        from atm_bd import cli

        monkeypatch.setattr(cli, "_reports_version", lambda *_args, **_kwargs: "v1.2.3")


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

        from atm_bd import lint, plugins, venvs

        monkeypatch.setattr(lint, "_assets", lambda repo, name: plugins.registry()[name])
        monkeypatch.setattr(
            venvs, "distribution", lambda name: SimpleNamespace(metadata={"Name": name}, version="0.25.20")
        )
        monkeypatch.setattr(venvs, "latest_released", lambda name: "1.0" if name == "demo" else "0.25.20")
        monkeypatch.setattr(venvs, "ensure", lambda dist, version: Path(sys.prefix) / "bin/python")
        monkeypatch.setattr(venvs, "floor_warning", lambda *_: None)
