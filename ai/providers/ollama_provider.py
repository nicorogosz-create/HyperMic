from typing import Optional

import requests

from ai.contracts import GenerationRequest, GenerationResponse
from ai.exceptions import (
    AIGenerationTimeoutError,
    AIInvalidResponseError,
    AIProviderConnectionError,
)


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        model: str,
        base_url: str = "http://127.0.0.1:11434",
        timeout: float = 60.0,
        session: Optional[requests.Session] = None
    ):
        if not model.strip():
            raise ValueError("El modelo de Ollama no puede estar vacío.")

        if timeout <= 0:
            raise ValueError("El timeout debe ser mayor que cero.")

        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        model = request.model or self.model

        payload = {
            "model": model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "stream": False,
            "options": {
                "temperature": request.temperature
            }
        }

        if request.max_tokens is not None:
            payload["options"]["num_predict"] = request.max_tokens

        try:
            response = self.session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.timeout
            )
        except requests.exceptions.Timeout as error:
            raise AIGenerationTimeoutError(
                f"Ollama excedió el timeout de {self.timeout} segundos."
            ) from error
        except requests.exceptions.ConnectionError as error:
            raise AIProviderConnectionError(
                "No se pudo conectar con el servidor Ollama."
            ) from error
        except requests.exceptions.RequestException as error:
            raise AIProviderConnectionError(
                "Ollama rechazó la solicitud HTTP."
            ) from error

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as error:
            raise AIInvalidResponseError(
                f"Ollama respondió con HTTP {response.status_code}."
            ) from error

        try:
            data = response.json()
        except (requests.exceptions.JSONDecodeError, ValueError) as error:
            raise AIInvalidResponseError(
                "Ollama devolvió JSON inválido."
            ) from error

        if not isinstance(data, dict):
            raise AIInvalidResponseError(
                "La respuesta de Ollama debe ser un objeto JSON."
            )

        message = data.get("message")

        if not isinstance(message, dict):
            raise AIInvalidResponseError(
                "La respuesta de Ollama no contiene message."
            )

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            raise AIInvalidResponseError(
                "La respuesta de Ollama está vacía o es inválida."
            )

        metadata = {
            key: value
            for key, value in data.items()
            if key not in {"message", "response"}
        }

        return GenerationResponse(
            content=content,
            model=data.get("model") or model,
            finish_reason=data.get("done_reason")
            if data.get("done")
            else None,
            metadata=metadata
        )
