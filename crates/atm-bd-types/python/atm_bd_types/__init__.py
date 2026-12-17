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
    Outcome,
    Params,
    PatchKind,
    PhaseConfig,
    PhaseFacts,
    PhaseFile,
    Plugin,
    PrBase,
    Profile,
    QaFail,
    QaPass,
    Refusal,
    RemoteBranch,
    Report,
    ReviewTarget,
    Route,
    Stack,
    StackFact,
    Stage,
    StartTransition,
    Status,
    TaskEvents,
    TaskFact,
    TaskState,
    Template,
    load_phase_config,
    same_agent,
)

Sha: typing.TypeAlias = str
Action: typing.TypeAlias = Assign | Report | Notify


class BeadStore(typing.Protocol):
    def refresh(self, bead_ids: builtins.list[str | None]) -> Refusal | None: ...
    def show(self, bead_id: str | None) -> Bead | Refusal: ...
    def target_layer(self, checked_bead: Bead) -> Layer | Refusal: ...
    def update(self, patch: BeadPatch, actor: str) -> Refusal | None: ...


class PhaseFiles(typing.Protocol):
    def load(self, path: str, profile: str) -> PhaseFile | Refusal: ...


class Cron(typing.Protocol):
    def decide(self, facts: PhaseFacts, params: Params) -> builtins.list[Action]: ...


AtmCommand: typing.TypeAlias = builtins.list[str]


@dataclasses.dataclass(frozen=True, slots=True)
class Queues:
    """The phase's open beads, each in exactly one group, and the commands the next cron tick would send."""

    ready: builtins.list[str]
    assigned: builtins.list[str]
    in_flight: builtins.list[str]
    blocked: builtins.list[str]
    next_actions: builtins.list[AtmCommand]


@dataclasses.dataclass(frozen=True, slots=True)
class PhaseContext:
    """What the core hands every profile method."""

    profile: str
    config: PhaseConfig | None
    plugin: dict[str, object]
    team: str
    identity: str
    beads_repo: pathlib.Path
    main_repo: pathlib.Path
    argv: builtins.list[str]


class PhaseProfile(typing.Protocol):
    """The one contract a profile implements: one method per atm-bd command."""

    def hook_adapters(self) -> builtins.dict[str, typing.Callable[[builtins.dict[str, str]], builtins.dict]]: ...
    def install(self, ctx: PhaseContext) -> builtins.list[str]: ...
    def upgrade(self, ctx: PhaseContext, *, from_version: str, to_version: str) -> builtins.list[str]: ...
    def start(self, ctx: PhaseContext) -> builtins.list[AtmCommand]: ...
    def stop(self, ctx: PhaseContext) -> builtins.list[AtmCommand]: ...
    def cancel(self, ctx: PhaseContext, reason: str) -> None: ...
    def validate(self, ctx: PhaseContext) -> builtins.list[Finding]: ...
    def cron(self, ctx: PhaseContext) -> builtins.list[AtmCommand]: ...
    def queues(self, ctx: PhaseContext) -> Queues: ...
    def console(self, ctx: PhaseContext) -> int: ...
    def session_context(self, ctx: PhaseContext, role: str) -> builtins.list[str]: ...


__all__ = [
    "Action",
    "Assign",
    "AssignTransition",
    "AssignVars",
    "AtmCommand",
    "Bead",
    "BeadPatch",
    "BeadStore",
    "CheckState",
    "CloseTransition",
    "CollectError",
    "Cron",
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
    "Outcome",
    "Params",
    "PatchKind",
    "PhaseConfig",
    "PhaseContext",
    "PhaseFacts",
    "PhaseFile",
    "PhaseFiles",
    "PhaseProfile",
    "Plugin",
    "PrBase",
    "Profile",
    "QaFail",
    "QaPass",
    "Queues",
    "Refusal",
    "RemoteBranch",
    "Report",
    "ReviewTarget",
    "Route",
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
    "load_phase_config",
    "same_agent",
]
