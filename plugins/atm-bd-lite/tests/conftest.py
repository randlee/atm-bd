"""Fixtures shared by the lite test suite."""

import subprocess

import pytest


@pytest.fixture
def compose_render():
    """Render one template with the same strict sc-compose invocation."""

    def render(root, file, var_file, *, output=None):
        command = [
            "sc-compose",
            "render",
            "--strict",
            "--root",
            str(root),
            "--file",
            str(file),
            "--var-file",
            str(var_file),
        ]
        if output is not None:
            command.extend(["--output", str(output)])
        return subprocess.run(command, capture_output=True, text=True, check=True)

    return render


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    """No test, or subprocess it starts, reads or writes the real HOME and its global session hooks."""
    monkeypatch.setenv("HOME", str(tmp_path_factory.mktemp("home")))
    monkeypatch.setenv("ATM_HOME", str(tmp_path_factory.mktemp("atm-home")))
