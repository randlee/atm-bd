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
    result = dispatch_gate_merge_tree(repo, "feature", "main", phase="wave-g", run=run)
    assert result.branch_on_origin is True
    assert result.base_branch_exists is True
    assert result.conflicting_files == ()
    assert [call[1] for call in calls] == ["fetch", "worktree", "rev-parse", "rev-parse", "merge-tree"]
