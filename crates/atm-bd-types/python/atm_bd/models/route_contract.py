"""Shared contract for profile route models and scripts."""

import importlib
import importlib.util
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SelfCertify(BaseModel):
    bead: str = Field(min_length=1)
    bd_state: Literal["closed", "claimed"]
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    pr: int = Field(gt=0)
    reason: str = Field(min_length=1)
    at: str = Field(min_length=1)


class PhaseVars(BaseModel):
    model_config = ConfigDict(extra="allow")
    phase: str = Field(min_length=1)
    self_certify: SelfCertify | None = None

    def ids(self) -> list[str]:
        return []


@contextmanager
def profile_modules(scripts: Path, specs):
    packages = {spec.partition(":")[0].split(".")[0] for spec in specs}
    foreign = {
        name
        for name in packages
        if ((scripts / name).exists() or (scripts / f"{name}.py").exists())
        and (origin := getattr(sys.modules.get(name), "__file__", None))
        and not Path(origin).resolve().is_relative_to(scripts.resolve())
    }
    saved = {key: sys.modules.pop(key) for key in list(sys.modules) if key.split(".", 1)[0] in foreign}
    sys.path.insert(0, str(scripts))
    try:
        yield
    finally:
        sys.path.remove(str(scripts))
        for key in list(sys.modules):
            if key.split(".", 1)[0] in foreign:
                del sys.modules[key]
        sys.modules.update(saved)


def load_model(spec: str, base: type[BaseModel] = PhaseVars) -> type:
    module, separator, name = spec.partition(":")
    if not separator or not module or not name:
        raise ValueError("MODEL_INVALID: use module:Class for a PhaseVars model")
    value = getattr(importlib.import_module(module), name)
    if not isinstance(value, type) or not issubclass(value, base):
        raise TypeError(f"MODEL_INVALID: choose a {base.__name__} model")
    return value


def load_script(path: Path):
    spec = importlib.util.spec_from_file_location("atm_bd_route_script", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"SCRIPT_INVALID: cannot load {path}; supply a Python script")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    run = getattr(module, "run", None)
    if not callable(run):
        raise TypeError(f"SCRIPT_INVALID: {path} must define run(req, vars, beads)")
    return run
