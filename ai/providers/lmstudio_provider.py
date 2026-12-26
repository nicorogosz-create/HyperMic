from typing import Optional

import requests

from ai.contracts import GenerationRequest, GenerationResponse
from ai.exceptions import (
    AIGenerationTimeoutError,
    AIInvalidResponseError,
    AIProviderConnectionError,
)


class LMStudioProvider:
    name = "lmstudio"

    def __init__(
        self,
        model: str,
        base_url: str = "http://127.0.0.1:1234/v1",
        timeout: float = 60.0,
        api_token: Optional[str] = None,
        session: Optional[requests.Session] = None
    ):
        if not model.strip():
            raise ValueError("El modelo de LM Studio no puede estar vacío.")

        if timeout <= 0:
            raise ValueError("El timeout debe ser mayor que cero.")

        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.api_token = api_token
        self.session = session or requests.Session()

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        model = request.model or self.model

        payload = {
            "model": model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "temperature": request.temperature,
            "stream": False
        }

        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        headers = {"Content-Type": "application/json"}

        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"

        try:
            response = self.session.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
                timeout=self.timeout
            )
        except requests.exceptions.Timeout as error:
            raise AIGenerationTimeoutError(
                f"LM Studio excedió el timeout de {self.timeout} segundos."
            ) from error
        except requests.exceptions.ConnectionError as error:
            raise AIProviderConnectionError(
                "No se pudo conectar con el servidor LM Studio."
            ) from error
        except requests.exceptions.RequestException as error:
            raise AIProviderConnectionError(
                "LM Studio rechazó la solicitud HTTP."
            ) from error

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as error:
            raise AIInvalidResponseError(
                f"LM Studio respondió con HTTP {response.status_code}."
            ) from error

        try:
            data = response.json()
        except (requests.exceptions.JSONDecodeError, ValueError) as error:
            raise AIInvalidResponseError(
                "LM Studio devolvió JSON inválido."
            ) from error

        if not isinstance(data, dict):
            raise AIInvalidResponseError(
                "La respuesta de LM Studio debe ser un objeto JSON."
            )

        choices = data.get("choices")

        if not isinstance(choices, list) or not choices:
            raise AIInvalidResponseError(
                "La respuesta de LM Studio no contiene choices."
            )

        choice = choices[0]

        if not isinstance(choice, dict):
            raise AIInvalidResponseError(
                "La respuesta de LM Studio contiene un choice inválido."
            )

        message = choice.get("message")

        if not isinstance(message, dict):
            raise AIInvalidResponseError(
                "La respuesta de LM Studio no contiene message."
            )

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            raise AIInvalidResponseError(
                "La respuesta de LM Studio está vacía o es inválida."
            )

        metadata = {
            key: value
            for key, value in data.items()
            if key not in {"choices"}
        }

        return GenerationResponse(
            content=content,
            model=data.get("model") or model,
            finish_reason=choice.get("finish_reason"),
            metadata=metadata
        )
