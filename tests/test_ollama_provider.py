import unittest
from unittest.mock import Mock

import requests

from ai.contracts import ChatMessage, GenerationRequest
from ai.exceptions import (
    AIGenerationTimeoutError,
    AIInvalidResponseError,
    AIProviderConnectionError,
)
from ai.providers.ollama_provider import OllamaProvider


class FakeResponse:

    def __init__(self, status_code=200, data=None, json_error=None):
        self.status_code = status_code
        self._data = data
        self._json_error = json_error

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.exceptions.HTTPError()
            error.response = self
            raise error

    def json(self):
        if self._json_error:
            raise self._json_error

        return self._data


class OllamaProviderTest(unittest.TestCase):

    def test_generates_response_and_sends_configured_model(self):
        session = Mock()
        session.post.return_value = FakeResponse(data={
            "model": "llama3.2:latest",
            "message": {"role": "assistant", "content": "Hola"},
            "done": True,
            "done_reason": "stop",
            "total_duration": 123
        })

        provider = OllamaProvider(
            model="llama3.2",
            base_url="http://127.0.0.1:11434/",
            timeout=12,
            session=session
        )
        request = GenerationRequest(
            messages=(ChatMessage(role="user", content="Decime hola"),),
            temperature=0.25,
            max_tokens=64
        )

        response = provider.generate(request)

        self.assertEqual(response.content, "Hola")
        self.assertEqual(response.model, "llama3.2:latest")
        self.assertEqual(response.finish_reason, "stop")

        session.post.assert_called_once_with(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": "llama3.2",
                "messages": [{"role": "user", "content": "Decime hola"}],
                "stream": False,
                "options": {
                    "temperature": 0.25,
                    "num_predict": 64
                }
            },
            timeout=12
        )

        payload = session.post.call_args.kwargs["json"]
        self.assertNotIn("max_tokens", payload["options"])

    def test_request_model_overrides_configured_model(self):
        session = Mock()
        session.post.return_value = FakeResponse(data={
            "model": "qwen2.5:7b",
            "message": {"role": "assistant", "content": "Respuesta"},
            "done": True
        })

        provider = OllamaProvider(model="llama3.2", session=session)
        response = provider.generate(GenerationRequest(
            messages=(ChatMessage(role="user", content="Pregunta"),),
            model="qwen2.5:7b"
        ))

        self.assertEqual(response.model, "qwen2.5:7b")
        payload = session.post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "qwen2.5:7b")

    def test_empty_or_malformed_response(self):
        session = Mock()
        session.post.side_effect = [
            FakeResponse(data={
                "model": "llama3.2",
                "message": {"role": "assistant", "content": "  "},
                "done": True
            }),
            FakeResponse(data={"model": "llama3.2", "done": True}),
            FakeResponse(data=[])
        ]

        provider = OllamaProvider(model="llama3.2", session=session)
        request = GenerationRequest(messages=(
            ChatMessage(role="user", content="Hola"),
        ))

        for _ in range(3):
            with self.assertRaises(AIInvalidResponseError):
                provider.generate(request)

    def test_response_field_does_not_replace_message_content(self):
        session = Mock()
        session.post.return_value = FakeResponse(data={
            "model": "llama3.2",
            "response": "Texto generado en el endpoint equivocado",
            "done": True
        })
        provider = OllamaProvider(model="llama3.2", session=session)

        with self.assertRaises(AIInvalidResponseError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_invalid_json(self):
        session = Mock()
        session.post.return_value = FakeResponse(
            json_error=ValueError("invalid JSON")
        )
        provider = OllamaProvider(model="llama3.2", session=session)

        with self.assertRaises(AIInvalidResponseError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_server_unavailable(self):
        session = Mock()
        session.post.side_effect = requests.exceptions.ConnectionError("offline")
        provider = OllamaProvider(model="llama3.2", session=session)

        with self.assertRaises(AIProviderConnectionError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_timeout(self):
        session = Mock()
        session.post.side_effect = requests.exceptions.Timeout("slow")
        provider = OllamaProvider(model="llama3.2", timeout=5, session=session)

        with self.assertRaises(AIGenerationTimeoutError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_http_error(self):
        session = Mock()
        session.post.return_value = FakeResponse(status_code=503, data={
            "error": "unavailable"
        })
        provider = OllamaProvider(model="llama3.2", session=session)

        with self.assertRaises(AIInvalidResponseError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))


if __name__ == "__main__":
    unittest.main()
