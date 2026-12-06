"""Report a rejected plan through a caller-supplied notifier."""

from collections.abc import Callable
from dataclasses import dataclass

from .prompt import Side


@dataclass(frozen=True)
class InvalidPlanNotice:
    scenario_id: str
    side: Side
    model_id: str
    validation_errors: tuple[str, ...]


class InvalidPlanError(RuntimeError):
    def __init__(self, notice: InvalidPlanNotice):
        self.notice = notice
        super().__init__(f"Invalid plan for {notice.scenario_id} ({notice.side}, {notice.model_id})")


def reject_invalid_plan(
    notice: InvalidPlanNotice,
    *,
    notify: Callable[[InvalidPlanNotice], None],
) -> None:
    """Notify once and abort the current planning attempt."""
    try:
        notify(notice)
    except Exception as error:
        raise InvalidPlanError(notice) from error
    raise InvalidPlanError(notice)
