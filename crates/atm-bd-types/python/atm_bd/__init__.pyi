from collections.abc import Callable
from pathlib import Path
from typing import Any

COMMAND_TIMEOUT_SECONDS: float
START_STOP_COMMAND_TIMEOUT_SECONDS: float
__version__: str | None
__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "ComposeRefusal",
    "__version__",
    "compose",
    "relations",
]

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
