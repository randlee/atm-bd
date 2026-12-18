"""Match a typed hook request to its phase profile's validated handler."""

from pathlib import Path

from atm_bd_types import ErrorId, HookReply, Refusal
from pydantic import ValidationError

from . import phase, plugins
from .models.route_contract import load_model, load_script, profile_modules
from .profile import route_table


def route(req, hook: str, repo: Path):
    kind, values = req.template_type(), req.template_vars()
    if kind is None or values is None:
        return HookReply.not_applicable()
    name = values.get("phase")
    if name != req.phase:
        return HookReply.not_applicable()
    path = phase._path(repo, req.phase)
    if isinstance(path, Refusal) or not path.is_file():
        return HookReply.not_applicable()
    config = phase._raw(path)
    if isinstance(config, Refusal):
        return config
    profile = (config.get("plugin") or {}).get("profile")
    if not isinstance(profile, str) or not profile:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="install the phase profile")
    root = plugins.profile_root(profile)
    if root is None:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="install the phase profile")
    row = next((r for r in route_table(root, profile) if r["hook"] == hook and kind in r["types"]), None)
    if row is None:
        return HookReply.not_applicable()
    source = root if (root / "scripts").is_dir() else root / "skills" / profile
    with profile_modules(source / "scripts", [row["model"]]):
        try:
            variables = load_model(row["model"]).model_validate(values)
        except ValidationError as error:
            issue = error.errors()[0]
            return Refusal(ErrorId.REQUEST_INVALID, field=".".join(map(str, issue["loc"])), fix=issue["msg"])
        return load_script(source / row["script"])(req, variables)
