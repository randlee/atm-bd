"""Bind ATM child commands to the identity carried by the hook request."""

import os
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def caller_identity(identity: str) -> Iterator[None]:
    previous = os.environ.get("ATM_IDENTITY")
    os.environ["ATM_IDENTITY"] = identity
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ATM_IDENTITY", None)
        else:
            os.environ["ATM_IDENTITY"] = previous
