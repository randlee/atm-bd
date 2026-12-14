"""Compatibility import for the shared hook doctor protocol."""

from atm_bd.hook_protocol import answer_doctor


def doctor_reply(raw: str | dict, _repo=None) -> dict | None:
    """Keep the former API while routing hook checks through the shared reply."""
    return answer_doctor(raw)
