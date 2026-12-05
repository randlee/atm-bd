from __future__ import annotations

import subprocess
from pathlib import Path

from atm_bd.git import _conflict_output, dispatch_gate_fetch, dispatch_gate_merge_tree, dispatch_gate_worktrees


def test_copied_merge_tree_parser_preserves_conflict_files_and_messages() -> None:
    stdout = (
        "tree-id\x00a.py\x00z.py\x00\x00"
        "1\x00a.py\x00CONFLICT (contents)\x00CONFLICT (content): Merge conflict in a.py\n\x00"
        "1\x00z.py\x00CONFLICT (contents)\x00CONFLICT (content): Merge conflict in z.py\n\x00"
    )

    assert _conflict_output(stdout) == (
        ("a.py", "z.py"),
        (
            "CONFLICT (content): Merge conflict in a.py",
            "CONFLICT (content): Merge conflict in z.py",
        ),
    )


def test_dispatch_gate_fetches_origin_lists_worktrees_and_checks_merge() -> None:
    repo = Path("/repo")
    calls: list[list[str]] = []

    def run(argv: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[1:] == ["fetch", "origin", "--prune"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[1:4] == ["worktree", "list", "--porcelain"]:
            return subprocess.CompletedProcess(
                argv,
                0,
                "worktree /repo\nHEAD aaaaaaa\nbranch refs/heads/main\n"
                "\nworktree /worktrees/phase\nHEAD bbbbbbb\nbranch refs/heads/feature\n",
                "",
            )
        if argv[1] == "rev-parse":
            return subprocess.CompletedProcess(argv, 0, "commit\n", "")
        if argv[1] == "merge-tree":
            return subprocess.CompletedProcess(argv, 0, "tree-id\n", "")
        raise AssertionError(f"unexpected command: {argv}")

    assert dispatch_gate_fetch(repo, phase="wave-g", run=run) is None
    rows = dispatch_gate_worktrees(repo, phase="wave-g", run=run)
    assert [(row.path, row.branch) for row in rows] == [
        ("/repo", "main"),
        ("/worktrees/phase", "feature"),
    ]
    result = dispatch_gate_merge_tree(repo, "feature", "main", "main", phase="wave-g", run=run)
    assert result.branch_on_origin is True
    assert result.base_branch_exists is True
    assert result.conflicting_files == ()
    assert [call[1] for call in calls] == ["fetch", "worktree", "rev-parse", "merge-tree"]


def test_merge_base_resolves_origin_branch_before_local_commit() -> None:
    calls = []

    def run(argv, **_kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "commit\n", "")

    result = dispatch_gate_merge_tree(Path("/repo"), "feature", "main", "topic", phase="lite", run=run)
    assert result.base_branch_exists
    assert calls[0] == ["git", "rev-parse", "--verify", "--quiet", "origin/topic^{commit}"]
    assert calls[1][1:3] == ["merge-tree", "--write-tree"]


def test_merge_base_resolves_sha_when_origin_ref_is_missing() -> None:
    calls = []
    sha = "0123456789abcdef0123456789abcdef01234567"

    def run(argv, **_kwargs):
        calls.append(argv)
        status = 1 if argv[-1] == f"origin/{sha}^{{commit}}" else 0
        return subprocess.CompletedProcess(argv, status, "commit\n", "")

    result = dispatch_gate_merge_tree(Path("/repo"), "feature", "main", sha, phase="lite", run=run)
    assert result.base_branch_exists
    assert calls[0][-1] == f"origin/{sha}^{{commit}}"
    assert calls[1] == ["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"]
    assert calls[2][1:3] == ["merge-tree", "--write-tree"]


def test_merge_base_unresolvable_remains_blocked() -> None:
    calls = []

    def run(argv, **_kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 1, "", "")

    sha = "0123456789abcdef0123456789abcdef01234567"
    result = dispatch_gate_merge_tree(Path("/repo"), "feature", "main", sha, phase="lite", run=run)
    assert result.base_branch_exists is False
    assert [call[-1] for call in calls] == [f"origin/{sha}^{{commit}}", f"{sha}^{{commit}}"]


def test_real_git_accepts_both_remote_branch_and_commit_base(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        result = subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True, timeout=30)
        return result.stdout.strip()

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    (tmp_path / "file.txt").write_text("content\n")
    git("add", "file.txt")
    git("commit", "-qm", "initial")
    commit = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/main", commit)
    git("update-ref", "refs/remotes/origin/feature", commit)
    for base in ("main", commit):
        result = dispatch_gate_merge_tree(tmp_path, "feature", "main", base, phase="lite")
        assert result.base_branch_exists is True
        assert result.conflicting_files == ()
    git("branch", "local-only", commit)
    held = dispatch_gate_merge_tree(tmp_path, "feature", "main", "local-only", phase="lite")
    assert held.base_branch_exists is False


def test_conflict_exit_without_files_refuses_with_remedy() -> None:
    from atm_bd_types import ErrorId, Refusal

    def run(argv, **_kwargs):
        return subprocess.CompletedProcess(argv, 1 if argv[1] == "merge-tree" else 0, "", "")

    result = dispatch_gate_merge_tree(Path("/repo"), "feature", "main", "main", phase="lite", run=run)
    assert isinstance(result, Refusal) and result.id == ErrorId.GIT_UNAVAILABLE
    assert "without listing files" in result.message()
    assert "inspect the repository and retry" in result.message()


def test_blank_target_is_refused_before_git_runs() -> None:
    from atm_bd_types import ErrorId, Refusal

    def run(*_args, **_kwargs):
        raise AssertionError("git must not run for a missing target")

    for target in ("", "   "):
        result = dispatch_gate_merge_tree(Path("/repo"), "feature", target, "main", phase="lite", run=run)
        assert isinstance(result, Refusal) and result.id == ErrorId.PHASE_CONFIG_INVALID
        assert "integration_branch" in result.message() and "then retry" in result.message()
