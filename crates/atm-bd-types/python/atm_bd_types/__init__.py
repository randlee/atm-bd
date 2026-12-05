"""atm-bd-types plug-in runtime surface (stub: stubs/atm_bd_types.pyi).

Every class is the Rust binding in `atm_bd_types._native`, except the runtime protocols and aliases
needed by Python callers. Their static signatures are owned by `src/python/stub.rs`; `test_stubs.py`
checks that this runtime surface matches the generated stub.
"""

import builtins
import dataclasses
import pathlib
import typing

from atm_bd_types._native import (
    Assign,
    AssignTransition,
    AssignVars,
    Bead,
    BeadPatch,
    CheckState,
    CloseTransition,
    CollectError,
    DispatchGate,
    ErrorId,
    FactKind,
    Finding,
    FixEvidence,
    Hook,
    HookAction,
    HookReply,
    HookRequest,
    Layer,
    Merged,
    Notify,
    Params,
    PatchKind,
    PhaseConfig,
    PhaseCron,
    PhaseFacts,
    PhaseFile,
    PhaseHook,
    Plugin,
    PluginEntryPoint,
    PrBase,
    Profile,
    QaFail,
    QaPass,
    Refusal,
    RemoteBranch,
    Report,
    ReviewTarget,
    Stack,
    StackFact,
    Stage,
    StartTransition,
    Status,
    TaskEvents,
    TaskFact,
    TaskState,
    Template,
    TopChecks,
    load_phase_config,
)
from atm_bd_types._stores import CacheStore, PhaseFilesCli

Sha: typing.TypeAlias = str
Action: typing.TypeAlias = Assign | Report | Notify


class BeadStore(typing.Protocol):
    def refresh(self, bead_ids: builtins.list[str | None]) -> Refusal | None: ...
    def show(self, bead_id: str | None) -> Bead | Refusal: ...
    def target_layer(self, checked_bead: Bead) -> Layer | Refusal: ...
    def update(self, patch: BeadPatch, actor: str) -> Refusal | None: ...


class PhaseFiles(typing.Protocol):
    def load(self, path: str, profile: str) -> PhaseFile | Refusal: ...


@dataclasses.dataclass(frozen=True, slots=True)
class PhaseContext:
    """Resolved shared inputs passed to the profile's phase methods."""

    config: PhaseConfig
    plugin: dict[str, object]
    team: str
    beads_repo: pathlib.Path
    main_repo: pathlib.Path


class PhaseProfile(typing.Protocol):
    """The one contract a profile plug-in implements: every extension point the shared core calls."""

    def name(self) -> str: ...
    def skill(self) -> str: ...
    def assets(self) -> pathlib.Path: ...
    def roles(self) -> dict[str, str]: ...
    def languages(self) -> builtins.list[str]: ...
    def hooks(self) -> builtins.list[PhaseHook]: ...
    def crons(self) -> builtins.list[PhaseCron]: ...
    def validate(self, ctx: PhaseContext) -> builtins.list[Finding]: ...
    def start(self, ctx: PhaseContext) -> None: ...
    def stop(self, ctx: PhaseContext) -> None: ...
    def install(self, repo: pathlib.Path) -> Refusal | None: ...
    def verify_dev_evidence(self, ctx: PhaseContext, req: HookRequest, bead: Bead) -> Refusal | None: ...
    def decide(self, facts: PhaseFacts, params: Params) -> builtins.list[Action]: ...
    def commands(self) -> builtins.list[tuple[str, str]]: ...
    def run_command(self, name: str, argv: builtins.list[str]) -> int: ...


__all__ = [
    "Action",
    "Assign",
    "AssignTransition",
    "AssignVars",
    "Bead",
    "BeadPatch",
    "BeadStore",
    "CacheStore",
    "CheckState",
    "CloseTransition",
    "CollectError",
    "DispatchGate",
    "ErrorId",
    "FactKind",
    "Finding",
    "FixEvidence",
    "Hook",
    "HookAction",
    "HookReply",
    "HookRequest",
    "Layer",
    "Merged",
    "Notify",
    "Params",
    "PatchKind",
    "PhaseConfig",
    "PhaseContext",
    "PhaseCron",
    "PhaseFacts",
    "PhaseFile",
    "PhaseFiles",
    "PhaseFilesCli",
    "PhaseHook",
    "PhaseProfile",
    "Plugin",
    "PluginEntryPoint",
    "PrBase",
    "Profile",
    "QaFail",
    "QaPass",
    "Refusal",
    "RemoteBranch",
    "Report",
    "ReviewTarget",
    "Sha",
    "Stack",
    "StackFact",
    "Stage",
    "StartTransition",
    "Status",
    "TaskEvents",
    "TaskFact",
    "TaskState",
    "Template",
    "TopChecks",
    "load_phase_config",
]
