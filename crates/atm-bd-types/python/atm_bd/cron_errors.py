"""Typed errors at the cron boundary."""

from atm_bd_types import Hook, Refusal


class CronFailure(Exception):
    def __init__(self, refusal: Refusal, remedy: str = "") -> None:
        self.refusal = refusal
        self.remedy = remedy
        super().__init__(self.message())

    def message(self) -> str:
        detail = self.refusal.message()
        return f"{detail} {self.remedy}" if self.remedy else detail


def start_failure(refusal: Refusal) -> CronFailure:
    return CronFailure(refusal, refusal.message(Hook.START))
