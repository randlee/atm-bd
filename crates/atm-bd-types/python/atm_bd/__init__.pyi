from atm_bd_types import Bead, Layer, Merged, QaFail, QaPass, Stack, Stage, Status

COMMAND_TIMEOUT_SECONDS: float
START_STOP_COMMAND_TIMEOUT_SECONDS: int
__version__: str | None
__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "__version__",
    "bead",
    "encode_evidence",
    "layer",
    "stack",
]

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
