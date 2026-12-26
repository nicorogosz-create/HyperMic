import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from core.orchestrator import Orchestrator
from core.services.library_service import LibraryService
from core.services.music_service import MusicService
from core.services.playlist_service import PlaylistService
from database.connection import Database
from database.track_repository import TrackRepository
from database.playlist_repository import PlaylistRepository
from spotify.adapter import SpotifyAdapter


class FakeSpotifyClient:

    def get_saved_tracks(self):
        return [
            {"track": {
                "id": "track-1",
                "name": "Test Song",
                "artists": [{"name": "Artist One"}],
                "album": {"name": "Test Album"},
                "duration_ms": 180000,
                "external_urls": {"spotify": "https://open.spotify.com/track/track-1"}
            }},
            {"track": {
                "id": "track-2",
                "name": "Second Song",
                "artists": [{"name": "Artist Two"}],
                "album": {"name": "Second Album"},
                "duration_ms": 200000,
                "external_urls": {"spotify": "https://open.spotify.com/track/track-2"}
            }}
        ]

    def get_playlists(self):
        return [{
            "id": "playlist-1",
            "name": "Integration Playlist",
            "description": "Temporary integration data",
            "owner": {"display_name": "Test Owner"},
            "tracks": {"total": 2},
            "external_urls": {"spotify": "https://open.spotify.com/playlist/playlist-1"}
        }]

    def get_playlist_items(self, playlist_id):
        if playlist_id != "playlist-1":
            return []

        return [
            {"item": {
                "id": "track-2",
                "name": "Second Song",
                "artists": [{"name": "Artist Two"}],
                "album": {"name": "Second Album"},
                "duration_ms": 200000,
                "external_urls": {"spotify": "https://open.spotify.com/track/track-2"}
            }, "added_at": "2026-12-26T12:00:00Z"},
            {"item": {
                "id": "track-1",
                "name": "Test Song",
                "artists": [{"name": "Artist One"}],
                "album": {"name": "Test Album"},
                "duration_ms": 180000,
                "external_urls": {"spotify": "https://open.spotify.com/track/track-1"}
            }, "added_at": "2026-12-26T12:01:00Z"}
        ]


class BackendIntegrationTest(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.database = Database(
            Path(temporary_directory.name) / "integration.sqlite3"
        )
        self.database.initialize()

        track_repository = TrackRepository(self.database)
        playlist_repository = PlaylistRepository(self.database)
        music_service = MusicService(track_repository)
        library_service = LibraryService(track_repository, music_service)
        playlist_service = PlaylistService(playlist_repository, music_service)

        self.track_repository = track_repository
        self.playlist_repository = playlist_repository
        self.library_service = library_service
        self.playlist_service = playlist_service
        self.orchestrator = Orchestrator(library_service, playlist_service)

    def test_full_backend_sync_is_idempotent(self):
        music_source = SpotifyAdapter(FakeSpotifyClient())

        first_result = self.orchestrator.sync_all(music_source)

        self.assertEqual(first_result["saved_tracks"], 2)
        self.assertEqual(first_result["playlist_count"], 1)
        self.assertEqual(first_result["relation_count"], 2)
        self.assertEqual(self.library_service.count(), 2)
        self.assertEqual(self.playlist_service.count(), 1)
        self.assertEqual(self.playlist_service.relation_count(), 2)

        with closing(self.database.connect()) as connection:
            positions = connection.execute(
                """
                SELECT t.spotify_id, pt.position
                FROM playlist_tracks pt
                JOIN tracks t ON t.id = pt.track_id
                JOIN playlists p ON p.id = pt.playlist_id
                WHERE p.spotify_id = 'playlist-1'
                ORDER BY pt.position
                """
            ).fetchall()

        self.assertEqual(
            [(row["spotify_id"], row["position"]) for row in positions],
            [("track-2", 1), ("track-1", 2)]
        )

        second_result = self.orchestrator.sync_all(music_source)

        self.assertEqual(second_result["saved_tracks"], 2)
        self.assertEqual(second_result["playlist_count"], 1)
        self.assertEqual(second_result["relation_count"], 2)
        self.assertEqual(self.library_service.count(), 2)
        self.assertEqual(self.playlist_service.count(), 1)
        self.assertEqual(self.playlist_service.relation_count(), 2)

        with closing(self.database.connect()) as connection:
            duplicate_tracks = connection.execute(
                """
                SELECT COUNT(*) FROM (
                    SELECT spotify_id
                    FROM tracks
                    WHERE spotify_id IS NOT NULL
                    GROUP BY spotify_id
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]
            duplicate_playlists = connection.execute(
                """
                SELECT COUNT(*) FROM (
                    SELECT spotify_id
                    FROM playlists
                    GROUP BY spotify_id
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]
            duplicate_positions = connection.execute(
                """
                SELECT COUNT(*) FROM (
                    SELECT playlist_id, position
                    FROM playlist_tracks
                    GROUP BY playlist_id, position
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]

        self.assertEqual(duplicate_tracks, 0)
        self.assertEqual(duplicate_playlists, 0)
        self.assertEqual(duplicate_positions, 0)


if __name__ == "__main__":
    unittest.main()
