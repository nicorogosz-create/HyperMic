import unittest
from unittest.mock import Mock

import requests

from ai.agent_manager import AgentManager
from ai.contracts import ChatMessage, GenerationRequest
from ai.exceptions import (
    AIGenerationTimeoutError,
    AIInvalidResponseError,
    AIProviderConnectionError,
)
from ai.providers.lmstudio_provider import LMStudioProvider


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


class LMStudioProviderTest(unittest.TestCase):

    def test_generates_response_and_registers_with_agent_manager(self):
        session = Mock()
        session.post.return_value = FakeResponse(data={
            "model": "lmstudio-model",
            "choices": [{
                "message": {"role": "assistant", "content": "Hola LM Studio"},
                "finish_reason": "stop"
            }],
            "usage": {"total_tokens": 12}
        })

        provider = LMStudioProvider(
            model="lmstudio-model",
            base_url="http://127.0.0.1:1234/v1/",
            timeout=15,
            api_token="test-token",
            session=session
        )
        manager = AgentManager()
        manager.register(provider)

        request = GenerationRequest(
            messages=(ChatMessage(role="system", content="Sé breve"),
                      ChatMessage(role="user", content="Hola")),
            temperature=0.25,
            max_tokens=64
        )

        response = manager.generate(request)

        self.assertEqual(response.content, "Hola LM Studio")
        self.assertEqual(response.model, "lmstudio-model")
        self.assertEqual(response.finish_reason, "stop")

        session.post.assert_called_once_with(
            "http://127.0.0.1:1234/v1/chat/completions",
            json={
                "model": "lmstudio-model",
                "messages": [
                    {"role": "system", "content": "Sé breve"},
                    {"role": "user", "content": "Hola"}
                ],
                "temperature": 0.25,
                "stream": False,
                "max_tokens": 64
            },
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer test-token"
            },
            timeout=15
        )

    def test_request_model_overrides_configured_model(self):
        session = Mock()
        session.post.return_value = FakeResponse(data={
            "model": "other-model",
            "choices": [{
                "message": {"role": "assistant", "content": "Respuesta"},
                "finish_reason": "stop"
            }]
        })

        provider = LMStudioProvider(model="default-model", session=session)
        response = provider.generate(GenerationRequest(
            messages=(ChatMessage(role="user", content="Pregunta"),),
            model="other-model"
        ))

        self.assertEqual(response.model, "other-model")
        payload = session.post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "other-model")
        self.assertNotIn("max_tokens", payload)

    def test_optional_token_is_omitted(self):
        session = Mock()
        session.post.return_value = FakeResponse(data={
            "model": "lmstudio-model",
            "choices": [{
                "message": {"role": "assistant", "content": "OK"},
                "finish_reason": "stop"
            }]
        })

        provider = LMStudioProvider(model="lmstudio-model", session=session)
        provider.generate(GenerationRequest(messages=(
            ChatMessage(role="user", content="Hola"),
        )))

        headers = session.post.call_args.kwargs["headers"]
        self.assertNotIn("Authorization", headers)

    def test_malformed_response(self):
        session = Mock()
        session.post.side_effect = [
            FakeResponse(data={"model": "lmstudio-model"}),
            FakeResponse(data={"choices": []}),
            FakeResponse(data={"choices": [{"message": {}}]}),
            FakeResponse(data=[])
        ]

        provider = LMStudioProvider(model="lmstudio-model", session=session)
        request = GenerationRequest(messages=(
            ChatMessage(role="user", content="Hola"),
        ))

        for _ in range(4):
            with self.assertRaises(AIInvalidResponseError):
                provider.generate(request)

    def test_invalid_json(self):
        session = Mock()
        session.post.return_value = FakeResponse(
            json_error=ValueError("invalid JSON")
        )
        provider = LMStudioProvider(model="lmstudio-model", session=session)

        with self.assertRaises(AIInvalidResponseError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_server_unavailable(self):
        session = Mock()
        session.post.side_effect = requests.exceptions.ConnectionError("offline")
        provider = LMStudioProvider(model="lmstudio-model", session=session)

        with self.assertRaises(AIProviderConnectionError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_timeout(self):
        session = Mock()
        session.post.side_effect = requests.exceptions.Timeout("slow")
        provider = LMStudioProvider(
            model="lmstudio-model",
            timeout=5,
            session=session
        )

        with self.assertRaises(AIGenerationTimeoutError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))

    def test_http_error(self):
        session = Mock()
        session.post.return_value = FakeResponse(status_code=503, data={
            "error": {"message": "unavailable"}
        })
        provider = LMStudioProvider(model="lmstudio-model", session=session)

        with self.assertRaises(AIInvalidResponseError):
            provider.generate(GenerationRequest(messages=(
                ChatMessage(role="user", content="Hola"),
            )))


if __name__ == "__main__":
    unittest.main()
