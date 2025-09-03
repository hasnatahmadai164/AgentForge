class AgentForgeError(Exception):
    """base class so callers can catch everything we raise on purpose"""


class ConfigError(AgentForgeError):
    pass


class GuardrailViolation(AgentForgeError):
    def __init__(self, message: str, reasons: list[str] | None = None):
        super().__init__(message)
        self.reasons = reasons or []


class ToolExecutionError(AgentForgeError):
    pass


class RetrievalError(AgentForgeError):
    pass


class RateLimitExceeded(AgentForgeError):
    def __init__(self, retry_after: float):
        super().__init__(f"rate limit exceeded, retry in {retry_after:.1f}s")
        self.retry_after = retry_after
