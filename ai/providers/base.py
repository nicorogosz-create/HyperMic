from typing import Protocol

from ai.contracts import GenerationRequest, GenerationResponse


class AIProvider(Protocol):

    name: str

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        """Generate a response without executing external actions."""
        ...
