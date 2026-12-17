"""Route a typed hook request to the phase profile's in-process handler."""

import re
import sys
import time
import tomllib
from pathlib import Path

from atm_bd_types import ErrorId, HookReply, Refusal
from pydantic import ValidationError

from . import phase, plugins
from .bd import Bd, BdError
from .models.beads import Bead
from .models.route_contract import load_model, load_script


def route(req, hook: str, repo: Path, *, bd=None):
    kind, values = req.template_type(), req.template_vars()
    if values is None:
        for path in (repo / ".atm-bd").glob("phase-*.toml"):
            config = phase._raw(path)
            if (
                isinstance(config, dict)
                and (root := config.get("root"))
                and (req.task_id == root or req.task_id.startswith(root + "."))
            ):
                return Refusal(ErrorId.REQUEST_INVALID, field="template", fix="use the template for this stage")
        return HookReply.not_applicable()
    if kind is None:
        return HookReply.not_applicable()
    name = values.get("phase")
    if isinstance(name, str) and name and name != req.phase:
        return HookReply.not_applicable()
    path = phase._path(repo, name if isinstance(name, str) and name else req.phase)
    if isinstance(path, Refusal) or not path.is_file():
        return HookReply.not_applicable()
    config = phase._raw(path)
    if isinstance(config, Refusal):
        return config
    root_id = config.get("root", "")
    if root_id and not (req.task_id == root_id or req.task_id.startswith(root_id + ".")):
        return HookReply.not_applicable()
    profile = (config.get("plugin") or {}).get("profile")
    if not isinstance(profile, str) or not profile:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase file needs a plugin profile")
    root = plugins.registry().get(profile)
    if root is None:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"install profile {profile}")
    profile_root = root / "skills" / profile
    if not (profile_root / "profile.toml").is_file():
        profile_root = root
    table = tomllib.loads((profile_root / "profile.toml").read_text()).get("routes", [])
    rows = [r for r in table if r["hook"] == hook]
    row = next((r for r in rows if kind in r["types"]), None) or next((r for r in rows if "_" in r["types"]), None)
    if row is None:
        return HookReply.not_applicable()
    source = root if (root / "scripts").is_dir() else root / "skills" / profile
    scripts = source / "scripts"
    package = row["model"].partition(":")[0].split(".")[0]
    cached = sys.modules.get(package)
    origin = getattr(cached, "__file__", None)
    foreign = bool(
        ((scripts / package).exists() or (scripts / f"{package}.py").exists())
        and origin
        and not Path(origin).resolve().is_relative_to(scripts.resolve())
    )
    saved = {
        key: sys.modules.pop(key)
        for key in list(sys.modules)
        if foreign and (key == package or key.startswith(package + "."))
    }
    sys.path.insert(0, str(scripts))
    try:
        try:
            variables = load_model(row["model"]).model_validate(values or {})
        except ValidationError as error:
            issue = error.errors()[0]
            return Refusal(ErrorId.REQUEST_INVALID, field=".".join(map(str, issue["loc"])), fix=issue["msg"])
        try:
            records = (bd or Bd(repo, deadline=time.monotonic() + 1.5)).show(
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
            or not task
            or (task.get("metadata") or {}).get("phase", variables.phase) != variables.phase
            or not stages
            or (row.get("stages") and not set(stages).intersection(row["stages"]))
        ):
            return HookReply.not_applicable()
        return load_script(source / row["script"])(
            req, variables, {key: Bead.model_validate(value) for key, value in beads.items()}
        )
    finally:
        sys.path.remove(str(scripts))
        if saved:
            for key in list(sys.modules):
                if key == package or key.startswith(package + "."):
                    del sys.modules[key]
            sys.modules.update(saved)
