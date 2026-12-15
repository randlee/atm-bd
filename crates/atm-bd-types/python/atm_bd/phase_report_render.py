"""Render phase-report snapshots with sc-compose."""

import argparse
import json
import shlex
import subprocess
import tempfile
from pathlib import Path

from .phase_report_layout import layout


def render(source: Path, destination: Path, tz: str) -> None:
    """Render the summary, each sprint, and the all-sprints page from JSON."""
    phase = json.loads(source.read_text(encoding="utf-8"))
    data = layout(phase, tz)
    data["source"] = str(source)
    data["command"] = shlex.join(
        ["python", "-m", "atm_bd.phase_report_render", str(source), str(destination), "--tz", tz]
    )
    destination.mkdir(parents=True, exist_ok=True)
    templates = Path(__file__).parent / "report_templates"
    with tempfile.TemporaryDirectory(prefix="atm-bd-report-") as temporary:
        root = Path(temporary)
        for template in templates.glob("*.j2"):
            text = template.read_text(encoding="utf-8")
            if template.name in ("summary.html.j2", "sprint.html.j2"):
                for include in ("_report.html.j2", "_report.css.j2", "_report.js.j2"):
                    text = text.replace(
                        '{% include "' + include + '" %}', (templates / include).read_text(encoding="utf-8")
                    )
            (root / template.name).write_text(text, encoding="utf-8")
        pages = [
            ("summary.html.j2", "index.html", [], "summary"),
            ("sprint.html.j2", "all-sprints.html", data["sprints"], "all"),
        ]
        pages += [("sprint.html.j2", f"sprint-{sprint['id']}.html", [sprint], "s") for sprint in data["sprints"]]
        for template, name, displayed, view in pages:
            values = {**data, "displayed_sprints": displayed, "view": view}
            (root / "layout.json").write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
            result = subprocess.run(
                [
                    "sc-compose",
                    "render",
                    "--strict",
                    "--check-render",
                    "--root",
                    ".",
                    "--file",
                    template,
                    "--var-file",
                    "layout.json",
                ],
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
            )
            (destination / name).write_text(result.stdout, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--tz", default="local")
    args = parser.parse_args()
    render(args.source, args.destination, args.tz)


if __name__ == "__main__":
    main()
