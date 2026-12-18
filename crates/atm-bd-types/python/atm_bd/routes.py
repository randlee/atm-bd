"""Route a typed hook request to the phase profile's in-process handler."""

import re
import time
from pathlib import Path

from atm_bd_types import ErrorId, HookReply, Refusal
from pydantic import ValidationError

from . import phase, plugins
from .bd import Bd, BdError
from .models.beads import Bead
from .models.route_contract import load_model, load_script, profile_modules
from .profile import route_table


def _under_root(task_id: str, root: str) -> bool:
    return task_id == root or task_id.startswith(root + ".")


def route(req, hook: str, repo: Path, *, bd=None):
    kind, values = req.template_type(), req.template_vars()
    if values is None:
        for path in (repo / ".atm-bd").glob("phase-*.toml"):
            config = phase._raw(path)
            if isinstance(config, dict) and (root := config.get("root")) and _under_root(req.task_id, root):
                return Refusal(ErrorId.REQUEST_INVALID, field="template", fix="use the template for this stage")
        return HookReply.not_applicable()
    if kind is None:
        return HookReply.not_applicable()
    name = values.get("phase")
    phase_name = name if isinstance(name, str) and name else req.phase
    if phase_name != req.phase:
        return HookReply.not_applicable()
    path = phase._path(repo, phase_name)
    if isinstance(path, Refusal) or not path.is_file():
        return HookReply.not_applicable()
    config = phase._raw(path)
    if isinstance(config, Refusal):
        return config
    root_id = config.get("root", "")
    if root_id and not _under_root(req.task_id, root_id):
        return HookReply.not_applicable()
    profile = (config.get("plugin") or {}).get("profile")
    if not isinstance(profile, str) or not profile:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase file needs a plugin profile")
    profile_root = plugins.profile_root(profile)
    if profile_root is None:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"install profile {profile}")
    table = route_table(profile_root, profile)
    row = next((r for r in table if r["hook"] == hook and kind in r["types"]), None) or next(
        (r for r in table if r["hook"] == hook and "_" in r["types"]), None
    )
    if row is None:
        return HookReply.not_applicable()
    source = profile_root if (profile_root / "scripts").is_dir() else profile_root / "skills" / profile
    scripts = source / "scripts"
    with profile_modules(scripts, [row["model"]]):
        flat = {
            key.removeprefix("certify_"): value
            for key, value in values.items()
            if key.startswith("certify_") and value not in (None, "")
        }
        if flat:
            values = {**values, "self_certify": flat}
        try:
            variables = load_model(row["model"]).model_validate(values or {})
        except ValidationError as error:
            issue = error.errors()[0]
            return Refusal(ErrorId.REQUEST_INVALID, field=".".join(map(str, issue["loc"])), fix=issue["msg"])
        if hook == "task.close" and variables.self_certify:
            if variables.self_certify.bead != req.task_id:
                return Refusal(ErrorId.REQUEST_INVALID, field="self_certify.bead", fix="use the task bead ID")
            return load_script(source / row["script"])(req, variables, {})
        try:
            records = (bd or Bd(repo, deadline=time.monotonic() + (3.0 if hook == "task.close" else 1.5))).show(
                list(dict.fromkeys([req.task_id, *variables.ids()]))
            )
        except BdError as error:
            if "no issues found matching the provided IDs" in str(error):
                return HookReply.not_applicable()
            return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=variables.phase, reason=str(error))
        beads = {b["id"]: b for b in records}
        task = beads.get(req.task_id, {})
        stages = [label for label in task.get("labels", []) if label.startswith("stage:")]
        phase_match = re.search(r"-phase-([a-z0-9]+)(?:[.-]|$)", str(task.get("id", "")))
        if (
            (phase_match and phase_match.group(1) != variables.phase)
            or (task.get("metadata") or {}).get("phase", variables.phase) != variables.phase
            or not stages
            or (row.get("stages") and not set(stages).intersection(row["stages"]))
        ):
            return HookReply.not_applicable()
        return load_script(source / row["script"])(
            req, variables, {key: Bead.model_validate(value) for key, value in beads.items()}
        )
