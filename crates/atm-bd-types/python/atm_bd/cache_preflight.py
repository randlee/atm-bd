"""Verify the cache binding in the Python environment running the installer."""

from __future__ import annotations

import importlib
import shlex
import sys

from atm_bd_types import ErrorId, Refusal

REQUIRED_VERSION = "0.2.0"
BEADS_CACHE_COMMIT = "8e883ee99cb9c34dfb89fb39e25323d54ae6f2ad"


class CachePreflightError(RuntimeError):
    """A typed refusal with build and installation instructions."""

    def __init__(self, reason: str) -> None:
        self.refusal = Refusal(ErrorId.CACHE_UNAVAILABLE, reason=reason)
        python = shlex.quote(sys.executable)
        remedy = (
            "Build and install bd-cache-rs 0.2.0 into this Python environment, then retry:\n"
            "bd_cache_build_dir=$(mktemp -d)\n"
            'git clone https://github.com/randlee/beads-cache.git "$bd_cache_build_dir/beads-cache"\n'
            f'git -C "$bd_cache_build_dir/beads-cache" checkout {BEADS_CACHE_COMMIT}\n'
            '(cd "$bd_cache_build_dir/beads-cache" && uvx maturin==1.16.0 build --locked --release '
            '--manifest-path crates/bd-cache-py/Cargo.toml --out "$bd_cache_build_dir/wheels")\n'
            f'uv pip install --python {python} "$bd_cache_build_dir"/wheels/bd_cache_rs-0.2.0-*.whl'
        )
        super().__init__(f"{self.refusal.message()}\n{remedy}")


def require_cache() -> None:
    """Refuse if the installed binding cannot load or is not exactly 0.2.0."""
    try:
        module = importlib.import_module("bd_cache_rs")
    except Exception as error:
        raise CachePreflightError(f"bd_cache_rs cannot be imported: {error}") from error
    version = getattr(module, "__version__", None)
    if version != REQUIRED_VERSION:
        raise CachePreflightError(f"bd_cache_rs version is {version!r}; required {REQUIRED_VERSION}")
