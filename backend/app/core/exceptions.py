"""Safe application errors for agent execution."""


class AgentExecutionException(Exception):
    """An expected, sanitized agent execution failure."""

    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
