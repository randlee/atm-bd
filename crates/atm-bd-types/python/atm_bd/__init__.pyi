from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Protocol

from atm_bd_types import Bead, Layer, Merged, QaFail, QaPass, Refusal, Stack, Stage, Status

from .beads import PhaseTreeBead as PhaseTreeBead

COMMAND_TIMEOUT_SECONDS: float
DEFAULT_SYNC_TIMEOUT_SECONDS: int
START_STOP_COMMAND_TIMEOUT_SECONDS: int
__version__: str | None
__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "DEFAULT_SYNC_TIMEOUT_SECONDS",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "ComposeRefusal",
    "PhaseTreeBead",
    "__version__",
    "bead",
    "compose",
    "encode_evidence",
    "layer",
    "qa_land_gate",
    "refresh",
    "relations",
    "stack",
]

class _RefreshCache(Protocol):
    def sync(self, phase: str, timeout: float, /) -> Mapping[str, Any]: ...
    def list(self, phase: str, status: str | None = ..., label: str | None = ...) -> Mapping[str, Any]: ...

def qa_land_gate(bead: Bead, tree: list[PhaseTreeBead], root: str) -> Refusal | None: ...
def refresh(
    cache: _RefreshCache,
    phase: str,
    timeout: float = ...,
) -> bool | Refusal: ...
def bead(
    id: str,
    status: Status,
    stage: Stage,
    assignee: str | None = ...,
    open_blockers: list[str] = ...,
    blocks_ids: list[str] = ...,
    branch: str | None = ...,
    stack_bead: str | None = ...,
    sprint: str | None = ...,
    phase: str | None = ...,
    checked_bead: str | None = ...,
    stack: Stack | None = ...,
) -> Bead: ...
def layer(branch: str, head: str, pr: int, base: str | None) -> Layer: ...
def stack(layers: list[Layer]) -> Stack: ...
def encode_evidence(evidence: Layer | QaPass | QaFail | Merged) -> str: ...

class ComposeRefusal(RuntimeError):
    code: str
    def __init__(self, code: str, detail: str) -> None: ...

def compose(
    op: str,
    request: dict[str, Any],
    repo: Path,
    *,
    preview: bool = ...,
    runner: Callable[[list[str], Path, int], tuple[int, str, str]] | None = ...,
) -> dict[str, Any]: ...
def relations(sidecar: Path, variables: dict[str, Any]) -> list[dict[str, str]]: ...
