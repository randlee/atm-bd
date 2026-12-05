#!/usr/bin/env python3
"""Render plugin D2 diagrams as standalone architecture pages."""

from __future__ import annotations

import argparse
import html
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(root: Path, *, check: bool = False) -> bool:
    clean = True
    for source in sorted(root.glob("plugins/*/diagrams/*.d2")):
        relative = source.relative_to(root)
        target = (
            root / "site" / "architecture" / relative.parts[1] / f"{source.stem}.html"
        )
        result = subprocess.run(
            ["d2", str(relative), "-"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        svg = result.stdout[result.stdout.index("<svg") :].strip()
        title = html.escape(relative.as_posix())
        page = f'<!doctype html>\n<html lang="en">\n<head><meta charset="utf-8"><title>{title}</title></head>\n<body>\n<h1>{title}</h1>\n{svg}\n</body>\n</html>\n'
        if check:
            if not target.is_file() or target.read_text(encoding="utf-8") != page:
                print(
                    f"diagram page differs: {target.relative_to(root)}", file=sys.stderr
                )
                clean = False
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(page, encoding="utf-8")
    return clean


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if generated pages differ"
    )
    args = parser.parse_args()
    try:
        return 0 if generate(ROOT, check=args.check) else 1
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f"diagram generation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
