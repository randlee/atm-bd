#!/usr/bin/env python3
"""Generate a minimal atm-bd profile package in a new directory."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

PROFILE = '''"""Generated {name} profile; replace the stubs with your phase policy."""

from pathlib import Path

from atm_bd_types import Hook, PhaseCron, PhaseHook


class PhaseProfile:
    def name(self):
        return "{name}"

    def skill(self):
        return "{name}"

    def assets(self):
        return Path(__file__).parent / "assets"

    def roles(self):
        return {{}}

    def languages(self):
        return []

    def hooks(self):
        return [
            PhaseHook(Hook.TASK_ASSIGN, "{module}_assign", 2500),
            PhaseHook(Hook.TASK_START, "{module}_start", 2500),
            PhaseHook(Hook.TASK_CLOSE, "{module}_close", 2500),
        ]

    def crons(self):
        return [PhaseCron("{name}", "0 * * * * *", "{module}_cron", "atm cron stop {name}")]

    def validate(self, ctx):
        return []

    def start(self, ctx):
        pass

    def stop(self, ctx):
        pass

    def install(self, repo):
        return None

    def verify_dev_evidence(self, ctx, req, bead):
        return None

    def decide(self, facts, params):
        return []

    def commands(self):
        return []

    def run_command(self, name, argv):
        raise ValueError(f"unknown profile command: {{name}}")
'''

HOOK = '''"""Generated task.{kind} hook; implement the profile policy here."""

import sys

from atm_bd_types import Hook, HookReply, HookRequest, Refusal

TIMEOUT_MS = 2500


def handle(request):
    return HookReply.not_applicable()


def main():
    request = HookRequest.parse(sys.stdin.read())
    reply = HookReply.refused(request) if isinstance(request, Refusal) else handle(request)
    print(reply.to_json(Hook.{hook}))


if __name__ == "__main__":
    main()
'''

CRON = '''"""Generated cron; the shared runner calls the profile's decide method."""

from atm_bd.cron import main

CRON_TIMEOUT_MS = 30000

if __name__ == "__main__":
    main()
'''


def render(name: str) -> dict[str, str]:
    """Return the complete initial profile tree, with no filesystem effects."""
    if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", name):
        raise ValueError(
            "name must use lowercase letters, digits and single hyphens, starting with a letter"
        )
    module = name.replace("-", "_")
    skill = f"src/{module}/assets/skills/{name}"
    files = {
        "pyproject.toml": (
            f'[build-system]\nrequires = ["setuptools>=68"]\nbuild-backend = "setuptools.build_meta"\n\n'
            f'[project]\nname = "{name}"\nversion = "0.1.0"\nrequires-python = ">=3.11"\n'
            f'dependencies = ["atm-bd"]\n\n[project.entry-points."atm_bd.plugins"]\n'
            f'"{name}" = "{module}:PhaseProfile"\n\n'
            f'[tool.setuptools.package-data]\n"{module}" = ["assets/skills/{name}/*", '
            f'"assets/skills/{name}/scripts/*", "assets/skills/{name}/templates/*"]\n'
        ),
        f"src/{module}/__init__.py": PROFILE.format(name=name, module=module),
        "README.md": (
            f"# {name} profile\n\n"
            f"Install this distribution into the environment that runs atm-bd, then run "
            f"`atm-bd install {name} --repo <repo>`. Select `{module}:PhaseProfile` in the phase file. "
            "Replace the hook, cron and template stubs with the profile's policy before use.\n"
        ),
        f"{skill}/SKILL.md": (
            f"---\nname: {name}\ndescription: Profile instructions for {name}.\n---\n\n"
            f"# {name}\n\nReplace this text with profile policy and operator instructions.\n"
        ),
        f"{skill}/policy.toml": "[params]\n",
        f"{skill}/profile.toml": (
            f'name = "{name}"\nstages = ["dev", "qa", "land"]\npolicy = "policy.toml"\n'
            f'cron = "scripts/{module}_cron.py"\n\n[hooks]\n'
            + "".join(
                f'"task.{kind}" = "scripts/{module}_{kind}.py"\n'
                for kind in ("assign", "start", "close")
            )
            + "\n[templates]\n"
            + "".join(
                f'{key} = "templates/{key}.md.j2"\n'
                for key in (
                    "refuse",
                    "dev-close",
                    "qa-pass",
                    "qa-findings",
                    "land-close",
                )
            )
        ),
        f"{skill}/scripts/{module}_cron.py": CRON,
    }
    for kind in ("assign", "start", "close"):
        files[f"{skill}/scripts/{module}_{kind}.py"] = HOOK.format(
            kind=kind, hook=f"TASK_{kind.upper()}"
        )
    for key in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close"):
        files[f"{skill}/templates/{key}.md.j2"] = f"{key}: replace this template.\n"
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="new profile name and destination directory")
    args = parser.parse_args()
    try:
        files = render(args.name)
    except ValueError as error:
        parser.error(str(error))
    destination = Path(args.name)
    try:
        destination.mkdir()
    except FileExistsError:
        parser.error(f"destination already exists: {destination}")
    for relative, content in files.items():
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(f"Created {destination}; implement its profile policy before use.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
