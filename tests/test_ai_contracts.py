import unittest

from ai.agent_manager import AgentManager
from ai.context_builder import ContextBuilder
from ai.contracts import (
    AgentProposal,
    ChatMessage,
    GenerationRequest,
    GenerationResponse,
)
from ai.exceptions import AIProviderNotFoundError


class FakeProvider:

    def __init__(self, name, content):
        self.name = name
        self.content = content
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        return GenerationResponse(
            content=self.content,
            model=self.name,
            finish_reason="stop"
        )


class FakeLibraryService:

    def get_all(self):
        from core.models.track import Track

        return [Track(
            spotify_id="track-1",
            title="Test Track",
            artists=["Test Artist"],
            album="Test Album",
            duration_ms=180000,
            source="spotify"
        )]


class FakePlaylistService:

    def get_all(self):
        return [{
            "spotify_id": "playlist-1",
            "name": "Test Playlist",
            "description": "Test",
            "owner_name": "Owner",
            "tracks_total": 1
        }]


class AIContractsTest(unittest.TestCase):

    def test_request_response_and_proposal(self):
        message = ChatMessage(role="user", content="Analiza mi biblioteca")
        request = GenerationRequest(messages=(message,), model="test-model")
        response = GenerationResponse(content="Análisis", model="test-model")
        proposal = AgentProposal(
            action="create_playlist",
            parameters={"name": "Nueva playlist"}
        )

        self.assertEqual(request.messages[0].content, "Analiza mi biblioteca")
        self.assertEqual(response.content, "Análisis")
        self.assertTrue(proposal.requires_authorization)

    def test_manager_registers_selects_and_generates(self):
        manager = AgentManager()
        ollama = FakeProvider("ollama", "Respuesta local")
        cloud = FakeProvider("cloud", "Respuesta externa")

        manager.register(ollama)
        manager.register(cloud)

        request = GenerationRequest(messages=(
            ChatMessage(role="user", content="Hola")
        ))

        first = manager.generate(request)
        selected = manager.generate(request, "cloud")

        self.assertEqual(first.content, "Respuesta local")
        self.assertEqual(selected.content, "Respuesta externa")
        self.assertEqual(manager.get_provider(), ollama)

        manager.set_default("cloud")
        self.assertEqual(manager.get_provider(), cloud)

    def test_manager_rejects_missing_provider(self):
        manager = AgentManager()

        with self.assertRaises(AIProviderNotFoundError):
            manager.generate(GenerationRequest(messages=()))

        with self.assertRaises(AIProviderNotFoundError):
            manager.set_default("missing")

    def test_context_builder_uses_services_only(self):
        builder = ContextBuilder(
            FakeLibraryService(),
            FakePlaylistService()
        )

        context = builder.build()

        self.assertEqual(len(context.tracks), 1)
        self.assertEqual(context.tracks[0]["id"], "track-1")
        self.assertEqual(context.tracks[0]["title"], "Test Track")
        self.assertEqual(len(context.playlists), 1)
        self.assertEqual(context.playlists[0]["id"], "playlist-1")
        self.assertEqual(context.playlists[0]["name"], "Test Playlist")


if __name__ == "__main__":
    unittest.main()
