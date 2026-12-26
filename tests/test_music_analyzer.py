import json
import unittest

from ai.agent_manager import AgentManager
from ai.context_builder import ContextBuilder
from ai.contracts import GenerationResponse
from ai.agents.music_analyzer import MusicAnalyzer
from ai.exceptions import (
    AIInvalidResponseError,
    AIProviderConnectionError,
)


class FakeProvider:

    name = "fake"

    def __init__(self, content=None, error=None):
        self.content = content
        self.error = error
        self.requests = []

    def generate(self, request):
        self.requests.append(request)

        if self.error:
            raise self.error

        return GenerationResponse(
            content=self.content,
            model="fake-model",
            finish_reason="stop"
        )


class FakeLibraryService:

    def __init__(self, tracks=None):
        self.tracks = tracks or []

    def get_all(self):
        return list(self.tracks)


class FakePlaylistService:

    def __init__(self, playlists=None, tracks=None):
        self.playlists = playlists or []
        self.tracks = tracks or {}

    def get_all(self):
        return list(self.playlists)

    def get_tracks(self, playlist_id):
        return self.tracks.get(playlist_id, [])


VALID_RESULT = {
    "description": "Colección basada en metadatos de rock alternativo.",
    "tags": [{
        "label": "rock alternativo",
        "confidence": 0.6,
        "evidences": ["Los artistas están asociados al género en metadatos externos"]
    }],
    "genres": [{
        "label": "rock",
        "confidence": 0.55,
        "evidences": ["Evidencia inferida desde nombres de artistas"]
    }],
    "artist_groups": [{
        "artist": "Artist One",
        "track_ids": ["track-1"],
        "confidence": 0.9,
        "evidences": ["El campo artists contiene Artist One"]
    }],
    "album_groups": [{
        "album": "Album One",
        "track_ids": ["track-1"],
        "confidence": 0.95,
        "evidences": ["El campo album contiene Album One"]
    }],
    "playlist_groups": [],
    "confidence": 0.55,
    "evidences": ["Solo se usaron título, artista y álbum"]
}


class MusicAnalyzerTest(unittest.TestCase):

    def make_track(self, spotify_id="track-1"):
        from core.models.track import Track

        return Track(
            spotify_id=spotify_id,
            title="Test Song",
            artists=["Artist One"],
            album="Album One",
            duration_ms=180000,
            source="local"
        )

    def test_analyze_selected_track_returns_typed_result(self):
        provider = FakeProvider(content=json.dumps(VALID_RESULT))
        manager = AgentManager()
        manager.register(provider)
        builder = ContextBuilder(
            FakeLibraryService([self.make_track(), self.make_track("track-2")]),
            FakePlaylistService()
        )
        analyzer = MusicAnalyzer(manager, builder)

        result = analyzer.analyze_tracks(("track-1",))

        self.assertEqual(result.description, VALID_RESULT["description"])
        self.assertEqual(result.tags[0].label, "rock alternativo")
        self.assertTrue(result.tags[0].is_hypothesis)
        self.assertEqual(result.artist_groups[0].track_ids, ("track-1",))
        self.assertEqual(len(manager.get_provider().requests), 1)

        prompt = manager.get_provider().requests[0].messages[-1].content
        self.assertIn("track-1", prompt)
        self.assertNotIn("track-2", prompt)

    def test_analyze_selected_playlist_returns_result(self):
        provider = FakeProvider(content=json.dumps(VALID_RESULT))
        manager = AgentManager()
        manager.register(provider)
        builder = ContextBuilder(
            FakeLibraryService([self.make_track()]),
            FakePlaylistService([{
                "spotify_id": "playlist-1",
                "name": "Test Playlist",
                "description": "Test",
                "owner_name": "Owner",
                "tracks_total": 1
            }], tracks={"playlist-1": [{"spotify_id": "track-1"}]})
        )
        analyzer = MusicAnalyzer(manager, builder)

        result = analyzer.analyze_playlist("playlist-1")

        self.assertEqual(result.description, VALID_RESULT["description"])
        prompt = manager.get_provider().requests[0].messages[-1].content
        self.assertNotIn("Test Playlist", prompt)
        self.assertIn("track-1", prompt)

    def test_playlist_context_excludes_tracks_outside_playlist(self):
        provider = FakeProvider(content=json.dumps(VALID_RESULT))
        manager = AgentManager()
        manager.register(provider)
        builder = ContextBuilder(
            FakeLibraryService([
                self.make_track("track-1"),
                self.make_track("track-2"),
            ]),
            FakePlaylistService(
                [{
                    "spotify_id": "playlist-1",
                    "name": "Test Playlist",
                    "description": "Test",
                    "owner_name": "Owner",
                    "tracks_total": 1,
                }],
                tracks={"playlist-1": [{"spotify_id": "track-1"}]},
            ),
        )
        analyzer = MusicAnalyzer(manager, builder)

        analyzer.analyze_playlist("playlist-1")

        prompt = manager.get_provider().requests[0].messages[-1].content
        self.assertIn("track-1", prompt)
        self.assertNotIn("track-2", prompt)

    def test_context_rejects_spotify_tracks(self):
        spotify_track = self.make_track("spotify-track")
        spotify_track.source = "spotify"
        builder = ContextBuilder(
            FakeLibraryService([spotify_track]),
            FakePlaylistService(),
        )

        context = builder.build(track_ids=("spotify-track",))

        self.assertEqual(context.tracks, ())

    def test_rejects_invalid_json(self):
        provider = FakeProvider(content="esto no es JSON")
        manager = AgentManager()
        manager.register(provider)
        analyzer = MusicAnalyzer(
            manager,
            ContextBuilder(
                FakeLibraryService([self.make_track()]),
                FakePlaylistService()
            )
        )

        with self.assertRaises(AIInvalidResponseError):
            analyzer.analyze_tracks(("track-1",))

    def test_rejects_incomplete_result(self):
        provider = FakeProvider(content=json.dumps({
            "description": "Análisis incompleto",
            "tags": []
        }))
        manager = AgentManager()
        manager.register(provider)
        analyzer = MusicAnalyzer(
            manager,
            ContextBuilder(
                FakeLibraryService([self.make_track()]),
                FakePlaylistService()
            )
        )

        with self.assertRaises(AIInvalidResponseError):
            analyzer.analyze_tracks(("track-1",))

    def test_rejects_empty_context(self):
        provider = FakeProvider(content=json.dumps(VALID_RESULT))
        manager = AgentManager()
        manager.register(provider)
        analyzer = MusicAnalyzer(
            manager,
            ContextBuilder(FakeLibraryService(), FakePlaylistService())
        )

        with self.assertRaises(AIInvalidResponseError):
            analyzer.analyze_tracks(("missing-track",))

    def test_provider_error_is_propagated(self):
        provider = FakeProvider(error=AIProviderConnectionError("sin conexión"))
        manager = AgentManager()
        manager.register(provider)
        analyzer = MusicAnalyzer(
            manager,
            ContextBuilder(
                FakeLibraryService([self.make_track()]),
                FakePlaylistService()
            )
        )

        with self.assertRaises(AIProviderConnectionError):
            analyzer.analyze_tracks(("track-1",))


if __name__ == "__main__":
    unittest.main()
