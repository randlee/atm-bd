"""Every lite test runs with HOME in a temp directory."""

import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    """No test, or subprocess it starts, reads or writes the real HOME and its global session hooks."""
    monkeypatch.setenv("HOME", str(tmp_path_factory.mktemp("home")))
    monkeypatch.setenv("ATM_HOME", str(tmp_path_factory.mktemp("atm-home")))
