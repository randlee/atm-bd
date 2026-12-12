from pathlib import Path
from typing import Any

COMMAND_TIMEOUT_SECONDS: float
START_STOP_COMMAND_TIMEOUT_SECONDS: float
__version__: str | None
__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "__version__",
    "relations",
]

def relations(sidecar: Path, variables: dict[str, Any]) -> list[dict[str, str]]: ...
