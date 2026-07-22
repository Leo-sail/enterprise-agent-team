class DomainError(Exception):
    """Base error for expected domain failures."""


class NotFoundError(DomainError):
    pass


class ConflictError(DomainError):
    pass


class AuthenticationError(DomainError):
    pass


class PolicyViolationError(DomainError):
    pass


class InvalidTransitionError(DomainError):
    pass


class PersistenceError(DomainError):
    pass


class ModelInvocationRequired(DomainError):
    def __init__(self, invocation_id: str) -> None:
        super().__init__(f"host model invocation is required: {invocation_id}")
        self.invocation_id = invocation_id
