from pathlib import Path
from types import SimpleNamespace

from atm_bd import cron_collect, git
from atm_bd_types import ErrorId, Refusal, Status


def test_collect_dispatch_gates_reuses_fetch_and_preserves_base_hold(monkeypatch):
    calls = []
    monkeypatch.setattr(git, "dispatch_gate_fetch", lambda *a, **k: calls.append("fetch"))
    monkeypatch.setattr(git, "dispatch_gate_worktrees", lambda *a, **k: calls.append("worktrees") or ())

    def facts(repo, branch, target, base, rows, **kwargs):
        calls.append((branch, base))
        return git.DispatchGateFacts(True, True, (), base == "present")

    monkeypatch.setattr(git, "dispatch_gate_facts", facts)
    beads = [SimpleNamespace(id=base, status=Status.OPEN, branch="topic", base=base) for base in ("present", "missing")]
    result = cron_collect.collect_dispatch_gates(Path("/repo"), "p", "main", beads)
    assert calls == ["fetch", "worktrees", ("topic", "present"), ("topic", "missing")]
    assert result["present"].base_branch_exists
    assert not result["missing"].base_branch_exists
    assert result["missing"].error is None


def test_collect_dispatch_gates_preserves_typed_refusal(monkeypatch):
    refusal = Refusal(ErrorId.GIT_UNAVAILABLE, phase="p", reason="unavailable")
    monkeypatch.setattr(git, "dispatch_gate_fetch", lambda *a, **k: refusal)
    bead = SimpleNamespace(id="one", status=Status.OPEN, branch="topic", base="main")
    result = cron_collect.collect_dispatch_gates(Path("/repo"), "p", "main", [bead])
    assert result["one"].error == refusal
