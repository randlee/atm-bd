"""Shared task.assign preparation.

Copied from hexide-bd plugins/hexide-bd/hexide_prepare_assignment.py:11-69 at 44beae4ae50820f67b9bdd979a3e6c5b116f6416;
profiles supply their supported stages; CacheStore remains the core adapter.
"""

import subprocess
import sys
from pathlib import Path

from atm_bd_types import Refusal, Stage

from atm_bd import COMMAND_TIMEOUT_SECONDS


def run_command(args, root):
    return subprocess.run(args, check=False, capture_output=True, text=True, cwd=root, timeout=COMMAND_TIMEOUT_SECONDS)


def record_phase(root: Path, bead_id: str, phase_root: str) -> None:
    try:
        result = run_command(
            ["bd", "update", bead_id, "--set-metadata", f"phase_bead={phase_root}"],
            root,
        )
        if result.returncode:
            raise ValueError(result.stderr.strip())
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        print(f"warning: unable to record phase for {bead_id}: {error}", file=sys.stderr)


def prepare_assignment(beads, owner, task_id, agent, caller, *, stages: frozenset[Stage]):
    """Apply the shared task.assign checks and guarded bead writes."""
    from atm_bd_types import AssignTransition as Transition
    from atm_bd_types import BeadPatch, ErrorId

    phase = owner.phase
    if isinstance(bead := beads.show(task_id), Refusal):
        if bead.id == ErrorId.BEAD_NOT_FOUND:
            return False
        return bead
    if bead.stage not in stages:
        return False
    if agent is None:
        return Refusal(ErrorId.REQUEST_INVALID, field="assignee")
    if caller != phase.phase_lead:
        return Refusal(ErrorId.ASSIGN_NOT_LEAD, lead=phase.phase_lead)
    if bead.open_blockers:
        return Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, ids=bead.open_blockers)

    match Transition.select(bead.status, bead.assignee, agent):
        case Transition.ASSIGN_SAME:  # T-ASSIGN-01
            patch = None
        case Transition.ASSIGN:  # T-ASSIGN-02
            patch = BeadPatch.assign(bead, agent)
        case Transition.ASSIGN_CLOSED:  # T-ASSIGN-03
            return Refusal(ErrorId.BEAD_CLOSED, bead=bead.id)
        case Transition.ASSIGN_NOT_READY:  # T-ASSIGN-04
            return Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, status=bead.status.name)

    if patch and (failed := beads.update(patch, actor=caller)) is not None:
        return failed
    if bead.phase is None:
        record_phase(owner.repo_root, bead.id, phase.key("root"))
    return True


class AssignmentAttempts:
    """Persist only emitted attempts; confirmation comes from the next ATM snapshot.

    Reuses cron's existing retry rotation and its validated state-file codec.
    Profiles pass their already-selected actions, preserving their own policy.
    """

    def __init__(self, state_dir: Path):
        from atm_bd.cron_execute import _read_keys

        self.attempts_path = state_dir / "assignment-attempts.json"
        self.retries_path = state_dir / "assignment-retries.json"
        self.cursor_path = state_dir / "assignment-cursor.json"
        self.previous_attempts = _read_keys(self.attempts_path)
        self.previous_retries = _read_keys(self.retries_path)
        self.cursor = min(_read_keys(self.cursor_path), default=None)
        self.retries = self.previous_retries
        self.selected = None

    def select(self, actions):
        from atm_bd.cron import _assignment_retry_actions

        actions, self.retries, held, self.selected = _assignment_retry_actions(
            actions, self.previous_attempts, self.previous_retries, self.cursor
        )
        return actions, held

    def acknowledge(self, attempted: set[str]) -> None:
        from atm_bd.cron_execute import _write_json

        if attempted or self.previous_attempts:
            _write_json(self.attempts_path, sorted(attempted))
        if self.retries or self.previous_retries:
            _write_json(self.retries_path, sorted(self.retries))
        if self.selected in attempted:
            _write_json(self.cursor_path, [self.selected])
