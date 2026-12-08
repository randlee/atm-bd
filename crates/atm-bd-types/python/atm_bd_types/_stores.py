"""Lazy composition of lite stores without an orchestration runtime dependency."""

from __future__ import annotations

from typing import Any

from atm_bd_types._native import ErrorId, Refusal


class PhaseFilesCli:
    def load(self, path: str, profile: str | None) -> Any:
        from atm_bd.store.phase import PhaseFilesCli as LitePhaseFiles

        return LitePhaseFiles().load(path, profile)


class CacheStore:
    __delegated__ = frozenset({"refresh", "show", "target_layer", "update", "list", "ready"})

    def __init__(self, store: Any) -> None:
        self._store = store

    @staticmethod
    def for_phase(phase: str) -> Any:
        try:
            from atm_bd.store.cache import CacheStore as LiteCacheStore
        except ModuleNotFoundError as exc:
            if exc.name != "bd_cache_rs":
                raise
            return Refusal(
                ErrorId.CACHE_UNAVAILABLE,
                phase=phase,
                reason="bd_cache_rs is not on PyPI; install the bd-cache-rs 0.2.0 wheel built from beads-cache "
                "into this environment, then retry",
            )
        result = LiteCacheStore.for_phase(phase)
        return result if isinstance(result, Refusal) else CacheStore(result)

    def __getattr__(self, name: str) -> Any:
        if name not in self.__delegated__:
            raise AttributeError(name)
        return getattr(self._store, name)
