import unittest

from core.models.playlist import Playlist
from core.models.playlist_entry import PlaylistEntry
from core.models.track import Track
from core.services.music_service import MusicService
from core.services.playlist_service import PlaylistService


class FakeTrackRepository:

    def __init__(self):
        self.saved = []

    def save(self, track):
        self.saved.append(track)
        return len(self.saved)


class FakePlaylistRepository:

    def __init__(self):
        self.playlists = []
        self.replaced = []

    def save(self, playlist):
        self.playlists.append(playlist)
        return len(self.playlists)

    def get_all(self):
        return list(self.playlists)

    def count(self):
        return len(self.playlists)

    def relation_count(self):
        return sum(len(relations) for _, relations in self.replaced)

    def replace_tracks(self, playlist_id, relations):
        self.replaced.append((playlist_id, relations))


class FakeMusicSource:

    def get_playlists(self):
        return [Playlist(
            spotify_id="playlist-1",
            name="Test Playlist",
            description="Test",
            owner_name="Owner",
            tracks_total=1,
            spotify_url="https://open.spotify.com/playlist/playlist-1"
        )]

    def get_playlist_entries(self, playlist_id):
        return [PlaylistEntry(
            track=Track(
                spotify_id="track-1",
                title="Track One",
                artists=["Artist One"],
                album="Album One",
                source="spotify"
            ),
            position=1,
            added_at="2026-12-26T12:00:00Z"
        )]


class PlaylistServiceTest(unittest.TestCase):

    def test_syncs_playlist_and_track_positions(self):
        track_repository = FakeTrackRepository()
        playlist_repository = FakePlaylistRepository()
        music_service = MusicService(track_repository)
        service = PlaylistService(playlist_repository, music_service)

        result = service.sync_playlists(FakeMusicSource())

        self.assertEqual(result["playlist_count"], 1)
        self.assertEqual(result["relation_count"], 1)
        self.assertEqual(service.count(), 1)
        self.assertIsInstance(service.get_all()[0], Playlist)

        playlist_id, relations = playlist_repository.replaced[0]
        self.assertEqual(playlist_id, 1)
        self.assertEqual(relations, [(1, 1, "2026-12-26T12:00:00Z")])


if __name__ == "__main__":
    unittest.main()
