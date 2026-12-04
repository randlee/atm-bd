"""Shared atm-bd hook plumbing."""

from importlib.metadata import PackageNotFoundError, version

COMMAND_TIMEOUT_SECONDS = 2.5
START_STOP_COMMAND_TIMEOUT_SECONDS = 30

try:
    __version__ = version("atm-bd")
except PackageNotFoundError:
    __version__ = None
