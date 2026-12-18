from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import line_budget


def _tree(root: Path) -> Path:
    (root / "pkg" / "tests").mkdir(parents=True)
    (root / "pkg" / "a.py").write_text("x = 1\ny = 2\n\n", encoding="utf-8")
    (root / "pkg" / "tests" / "test_a.py").write_text("z = 3\n" * 50, encoding="utf-8")
    (root / "pkg" / "test_b.py").write_text("w = 4\n" * 20, encoding="utf-8")
    return root / "pkg"


def test_counts_lines_and_skips_tests(tmp_path, capsys):
    root = _tree(tmp_path)
    assert line_budget.main(["--budget", "3", str(root)]) == 0
    out = capsys.readouterr().out
    assert f"{root}: 3\n" in out
    assert "total: 3 (budget 3; -997 lines above the 1000-line target)" in out


def test_over_budget_fails_with_remedy(tmp_path, capsys):
    root = _tree(tmp_path)
    assert line_budget.main(["--budget", "2", str(root)]) == 1
    assert capsys.readouterr().err == (
        "LINE_BUDGET_EXCEEDED: non-test Python is 3 lines, budget 2. Remove 1 lines, then retry. "
        'Over line_budget: file it for the architect\'s triage (architect role, "Line-budget overruns"); never route it to the owner.\n'
    )


def test_missing_root_refuses(tmp_path):
    missing = tmp_path / "gone"
    try:
        line_budget.main(["--budget", "1", str(missing)])
    except SystemExit as exit_:
        assert str(exit_) == (
            f"LINE_BUDGET_ROOT_MISSING: {missing} is not a directory. "
            "Fix the root path in .github/workflows/ci.yml, then retry."
        )
    else:
        raise AssertionError("missing root did not refuse")


def test_skips_only_comment_lines(tmp_path):
    root = _tree(tmp_path)
    (root / "a.py").write_text(
        '# comment\n  # indented comment\n\t# tabbed comment\n\nx = "# value"  # inline\n"""docstring\ntext\n"""\n',
        encoding="utf-8",
    )
    assert line_budget.count([root])[str(root / "a.py")] == 5
