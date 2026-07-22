from .domain import TaskStatus
from .errors import InvalidTransitionError


class TaskStateMachine:
    _allowed: dict[TaskStatus, frozenset[TaskStatus]] = {
        TaskStatus.QUEUED: frozenset({TaskStatus.RUNNING, TaskStatus.CANCELLED}),
        TaskStatus.RUNNING: frozenset(
            {
                TaskStatus.WAITING_APPROVAL,
                TaskStatus.REVIEWING,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
            }
        ),
        TaskStatus.WAITING_APPROVAL: frozenset(
            {TaskStatus.RUNNING, TaskStatus.REJECTED, TaskStatus.CANCELLED}
        ),
        TaskStatus.REVIEWING: frozenset(
            {
                TaskStatus.COMPLETED,
                TaskStatus.RUNNING,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
            }
        ),
        TaskStatus.FAILED: frozenset({TaskStatus.RETRYING}),
        TaskStatus.RETRYING: frozenset(
            {TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED}
        ),
        TaskStatus.COMPLETED: frozenset(),
        TaskStatus.CANCELLED: frozenset(),
        TaskStatus.REJECTED: frozenset(),
    }

    @classmethod
    def ensure_allowed(cls, current: TaskStatus, target: TaskStatus) -> None:
        if target not in cls._allowed[current]:
            raise InvalidTransitionError(f"transition is not allowed: {current} -> {target}")

