"""Bounded, scoped bead queries shared with profiles."""

from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def list_phase_beads(phase: str, run: Callable[[list[str]], T], *, include_closed: bool = False) -> T:
    args = ["--readonly", "list", "-l", f"phase-{phase}", "--exclude-label", "anchor"]
    return run([*args, *(["--all"] if include_closed else []), "-n", "0", "--json"])


def list_beads_by_id(ids: list[str], run: Callable[[list[str]], T]) -> T:
    return run(
        ["list", "--id", ",".join(ids), "--status", "open,in_progress,blocked,deferred,closed", "-n", "0", "--json"]
    )


def list_children(parent: str, run: Callable[[list[str]], T]) -> T:
    return run(["list", "--parent", parent, "--all", "-n", "0", "--json"])


def show_beads(ids: list[str], run: Callable[[list[str]], T]) -> T:
    return run(["show", *ids, "--json"])


def ready_beads(phase: str, run: Callable[[list[str]], T]) -> T:
    return run(["ready", "-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"])


def close_bead(ident: str, run: Callable[[list[str]], T]) -> T:
    return run(["close", ident, "--reason", "children closed", "--json"])


def issue_prefix(run: Callable[[list[str]], T]) -> T:
    return run(["config", "get", "issue_prefix"])


def doctor(run: Callable[[list[str]], T]) -> T:
    return run(["doctor", "--json"])
