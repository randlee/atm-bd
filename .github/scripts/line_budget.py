"""Fail when atm-bd's non-test Python grows past its line budget (abd-1ua.19).

Rand (5 Dec 13:38): the whole atm-bd project should be under 1,000 lines of
Python. Counts lines of every .py file under the given roots, excluding tests
and comment-only lines; blank lines and docstrings count.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

TARGET = 1000


def count(roots: list[Path]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for root in roots:
        if not root.is_dir():
            raise SystemExit(
                f"LINE_BUDGET_ROOT_MISSING: {root} is not a directory. Fix the root path in .github/workflows/ci.yml, then retry."
            )
        for path in sorted(root.rglob("*.py")):
            if "tests" in path.relative_to(root).parts or path.name.startswith("test_"):
                continue
            totals[str(path)] = sum(
                not line.lstrip().startswith("#")
                for line in path.read_text(encoding="utf-8").splitlines()
            )
    return totals


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args(argv)
    totals = count(args.roots)
    total = sum(totals.values())
    for root in args.roots:
        part = sum(n for p, n in totals.items() if Path(p).is_relative_to(root))
        print(f"{root}: {part}")
    print(
        f"total: {total} (budget {args.budget}; {total - TARGET} lines above the {TARGET}-line target)"
    )
    if total > args.budget:
        print(
            f"LINE_BUDGET_EXCEEDED: non-test Python is {total} lines, budget {args.budget}. "
            f"Remove {total - args.budget} lines, then retry. "
            'Over line_budget: file it for the architect\'s triage (architect role, "Line-budget overruns"); never route it to the owner.',
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
