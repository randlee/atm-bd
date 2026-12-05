"""Shared fixtures for the wheel tests: the requests ATM sends a hook, and the crate paths."""

from __future__ import annotations

import json
from pathlib import Path

CRATE = Path(__file__).resolve().parents[2]

SHA = "0123456789abcdef0123456789abcdef01234567"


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


class StubProfile:
    """A complete PhaseProfile for tests; `roles.toml` in its asset directory supplies roles and languages."""

    def __init__(self, assets: Path, name: str = "stub", skill: str = "stub-skill") -> None:
        self._assets, self._name, self._skill = assets, name, skill
        self.installed: list[Path] = []

    def _manifest(self) -> dict:
        import tomllib

        path = self._assets / "roles.toml"
        return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def name(self) -> str:
        return self._name

    def skill(self) -> str:
        return self._skill

    def assets(self) -> Path:
        return self._assets

    def roles(self) -> dict[str, str]:
        return self._manifest().get("roles", {})

    def languages(self) -> list[str]:
        return self._manifest().get("languages", [])

    def hooks(self) -> list:
        return []

    def crons(self) -> list:
        return []

    def validate(self, _ctx) -> list:
        return []

    def start(self, _ctx) -> None:
        pass

    def stop(self, _ctx) -> None:
        pass

    def install(self, repo: Path):
        self.installed.append(repo)

    def verify_dev_evidence(self, _ctx, _req, _bead):
        return None

    def decide(self, _facts, _params) -> list:
        return []

    def commands(self) -> list[tuple[str, str]]:
        return []

    def run_command(self, name: str, _argv: list[str]) -> int:
        raise ValueError(f"no command {name!r}")


def stub_profiles(monkeypatch, sources: dict[str, Path]) -> dict[str, StubProfile]:
    """Register one StubProfile per plugin name in place of the installed entry points."""
    from atm_bd import plugins

    loaded = {name: StubProfile(source) for name, source in sources.items()}
    monkeypatch.setattr(plugins, "profiles", lambda: (loaded, []))
    return loaded
