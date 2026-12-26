import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from core.models.playlist import Playlist
from core.models.track import Track
from database.connection import Database
from database.playlist_repository import PlaylistRepository
from database.track_repository import TrackRepository


class PlaylistRepositoryTest(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.database = Database(
            Path(temporary_directory.name) / "test.sqlite3"
        )
        self.database.initialize()
        self.track_repository = TrackRepository(self.database)
        self.playlist_repository = PlaylistRepository(self.database)

    def test_playlist_tracks_are_upserted_and_replaced(self):
        track = Track(
            spotify_id="track-1",
            title="Test Song",
            artists=["Test Artist"],
            album="Test Album",
            duration_ms=180000,
            spotify_url="https://open.spotify.com/track/track-1",
            source="spotify"
        )

        first_track_id = self.track_repository.save(track)
        second_track_id = self.track_repository.save(track)

        playlist = Playlist(
            spotify_id="playlist-1",
            name="Test Playlist",
            description="Test",
            owner_name="Owner",
            tracks_total=1,
            spotify_url="https://open.spotify.com/playlist/playlist-1"
        )

        first_playlist_id = self.playlist_repository.save(playlist)
        second_playlist_id = self.playlist_repository.save(playlist)

        self.playlist_repository.replace_tracks(
            first_playlist_id,
            [(first_track_id, 1, "2026-12-26T12:00:00Z")]
        )
        self.playlist_repository.replace_tracks(
            first_playlist_id,
            [(second_track_id, 1, "2026-12-26T12:30:00Z")]
        )

        with closing(self.database.connect()) as connection:
            track_count = connection.execute(
                "SELECT COUNT(*) FROM tracks"
            ).fetchone()[0]
            playlist_count = connection.execute(
                "SELECT COUNT(*) FROM playlists"
            ).fetchone()[0]
            relation_count = connection.execute(
                "SELECT COUNT(*) FROM playlist_tracks"
            ).fetchone()[0]
            duplicate_tracks = connection.execute(
                """
                SELECT COUNT(*)
                FROM (
                    SELECT spotify_id
                    FROM tracks
                    WHERE spotify_id IS NOT NULL
                    GROUP BY spotify_id
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]
            duplicate_positions = connection.execute(
                """
                SELECT COUNT(*)
                FROM (
                    SELECT playlist_id, position
                    FROM playlist_tracks
                    GROUP BY playlist_id, position
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]

        self.assertEqual(first_track_id, second_track_id)
        self.assertEqual(first_playlist_id, second_playlist_id)
        self.assertEqual(track_count, 1)
        self.assertEqual(playlist_count, 1)
        self.assertEqual(relation_count, 1)
        self.assertEqual(duplicate_tracks, 0)
        self.assertEqual(duplicate_positions, 0)


if __name__ == "__main__":
    unittest.main()
