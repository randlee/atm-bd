"""Phase-file loader copied from atm-bd-orchestration 9ab8be4; loads the profile the phase file names."""

import tomllib
from pathlib import Path

from atm_bd_types import ErrorId, Refusal
from atm_bd_types._native import _phase_file


class PhaseFilesCli:
    def load(self, path: str, profile: str | None):
        try:
            file = Path(path).resolve()
            with file.open("rb") as source:
                config = tomllib.load(source)
            lead = config["phase-lead"]
            if not isinstance(lead, str) or not lead:
                raise ValueError("missing phase-lead")
            branch = config.get("integration_branch")
            if "integration_branch" in config and (not isinstance(branch, str) or not branch.strip()):
                return Refusal(
                    ErrorId.PHASE_CONFIG_INVALID,
                    cause="integration_branch must be a non-empty branch name string",
                    remedy="Set integration_branch at the top level of the phase file, then retry.",
                )
            plugin = config.get("plugin", {})
            name = plugin.get("profile") if isinstance(plugin, dict) else None
            skill = file.parent.parent / ".claude" / "skills" / str(name)
            if not isinstance(name, str) or Path(name).name != name or not (skill / "profile.toml").is_file():
                return Refusal(ErrorId.PROFILE_MISMATCH, path=path, profile=profile or str(name))
            with (skill / "profile.toml").open("rb") as source:
                manifest = tomllib.load(source)
            if profile not in (None, manifest["name"]):
                return Refusal(ErrorId.PROFILE_MISMATCH, path=str(skill / "profile.toml"), profile=profile)
            templates = manifest.get("templates", {})
            values = []
            for key in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close"):
                full = (skill / templates[key]).resolve() if key in templates else None
                if full and not full.is_file():
                    remedy = f"profile.toml names a missing template; run atm-bd install {name}, then retry"
                    return Refusal(ErrorId.PHASE_UNREADABLE, path=str(full), profile=manifest["name"], reason=remedy)
                values.append((str(full), str(skill), full.read_bytes()) if full else ("", str(skill), b""))
            keys = [(k, v) for k, v in config.items() if k not in {"root", "repo"} and isinstance(v, str)]
            keys.extend((k, v) for k, v in plugin.items() if k != "integration_branch" and isinstance(v, str))
            return _phase_file(manifest["name"], lead, values, keys)
        except (OSError, ValueError, KeyError, TypeError, tomllib.TOMLDecodeError) as exc:
            return Refusal(ErrorId.PHASE_UNREADABLE, path=path, profile=profile or "", reason=str(exc))
