"""Typed errors at the cron boundary."""

from atm_bd_types import Hook, Refusal


class CommandFailure(RuntimeError):
    """A standard refusal rendered for the atm-bd command surface."""


class CronFailure(Exception):
    def __init__(self, refusal: Refusal, remedy: str = "", *, formatted: str | None = None) -> None:
        self.refusal = refusal
        self.remedy = remedy
        self.formatted = formatted
        super().__init__(self.message())

    def message(self) -> str:
        if self.formatted is not None:
            return self.formatted
        detail = self.refusal.message()
        return f"{detail} {self.remedy}" if self.remedy else detail


def start_failure(refusal: Refusal) -> CronFailure:
    return CronFailure(refusal, formatted=refusal.message(Hook.START))
