class AIError(Exception):
    """Base error for the AI engine."""


class AIProviderNotFoundError(AIError):
    """Raised when a requested provider is not registered."""


class AIProviderConnectionError(AIError):
    """Raised when a provider cannot be reached."""


class AIGenerationTimeoutError(AIError):
    """Raised when generation exceeds the configured timeout."""


class AIInvalidResponseError(AIError):
    """Raised when a provider returns an invalid response."""
