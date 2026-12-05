import shutil
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest


@pytest.mark.skipif(
    shutil.which("d2") is None, reason="d2 is required to render diagram fixtures"
)
def test_generate_and_check_detects_drift(tmp_path: Path) -> None:
    spec = spec_from_file_location(
        "gen_diagram_pages", Path(__file__).parents[1] / "gen_diagram_pages.py"
    )
    assert spec and spec.loader
    generator = module_from_spec(spec)
    spec.loader.exec_module(generator)
    diagram = tmp_path / "plugins/example/diagrams/flow.d2"
    diagram.parent.mkdir(parents=True)
    diagram.write_text("a -> b\n", encoding="utf-8")
    page = tmp_path / "site/architecture/example/flow.html"

    assert generator.generate(tmp_path)
    output = page.read_text(encoding="utf-8")
    assert "plugins/example/diagrams/flow.d2" in output
    assert "<svg" in output
    assert generator.generate(tmp_path, check=True)
    assert page.read_text(encoding="utf-8") == output
    page.write_text("out of date", encoding="utf-8")
    assert not generator.generate(tmp_path, check=True)
    assert page.read_text(encoding="utf-8") == "out of date"
