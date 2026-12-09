"""Every lite test runs with HOME in a temp directory."""

import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    """No test reads or writes the real HOME, so no test can touch the global session hooks."""
    monkeypatch.setenv("HOME", str(tmp_path_factory.mktemp("home")))
