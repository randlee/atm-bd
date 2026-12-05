"""Phase-file loader copied from atm-bd-orchestration 9ab8be4; the profile names itself and its skill."""

import tomllib
from pathlib import Path

from atm_bd_types import ErrorId, Refusal
from atm_bd_types._native import _phase_file

from atm_bd import plugins


class PhaseFilesCli:
    def load(self, path: str, profile: str):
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
            if not isinstance(plugin, dict) or not isinstance(plugin.get("profile"), str):
                return Refusal(ErrorId.PROFILE_MISMATCH, path=path, profile=profile)
            try:
                loaded = plugins.load_profile(plugin["profile"])
            except plugins.ProfileUnavailable as error:
                return error.refusal
            if loaded.name() != profile:
                return Refusal(ErrorId.PROFILE_MISMATCH, path=path, profile=profile)
            root = file.parent.parent
            skill = root / ".claude" / "skills" / loaded.skill()
            with (skill / "profile.toml").open("rb") as source:
                manifest = tomllib.load(source)
            if manifest.get("name") != profile:
                return Refusal(ErrorId.PROFILE_MISMATCH, path=str(skill / "profile.toml"), profile=profile)
            templates = manifest["templates"]
            values = []
            for name in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close"):
                full = (skill / templates[name]).resolve()
                values.append((str(full), str(skill), full.read_bytes()))
            keys = [(k, v) for k, v in config.items() if k not in {"root", "repo"} and isinstance(v, str)]
            keys.extend(
                (k, v) for k, v in plugin.items() if k not in {"profile", "integration_branch"} and isinstance(v, str)
            )
            return _phase_file(profile, lead, values, keys)
        except (OSError, ValueError, KeyError, TypeError, tomllib.TOMLDecodeError) as exc:
            return Refusal(ErrorId.PHASE_UNREADABLE, path=path, profile=profile, reason=str(exc))
