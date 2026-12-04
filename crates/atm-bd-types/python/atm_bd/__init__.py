"""Shared atm-bd hook plumbing."""

from importlib.metadata import PackageNotFoundError, version

COMMAND_TIMEOUT_SECONDS = 2.5

try:
    __version__ = version("atm-bd")
except PackageNotFoundError:
    __version__ = "0.0.0"
