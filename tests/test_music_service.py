import unittest

from core.models.track import Track
from core.services.music_service import MusicService


class FakeTrackRepository:

    def __init__(self):
        self.saved = []

    def save(self, track):
        self.saved.append(track)
        return 42


class MusicServiceTest(unittest.TestCase):

    def test_saves_normalized_track(self):
        repository = FakeTrackRepository()
        service = MusicService(repository)
        track = Track(
            spotify_id="track-1",
            title="Test Song",
            artists=["Artist A", "Artist B"],
            album="Test Album",
            source="spotify"
        )

        track_id = service.save_track(track)

        self.assertEqual(track_id, 42)
        self.assertEqual(len(repository.saved), 1)
        self.assertIs(repository.saved[0], track)

    def test_rejects_missing_track(self):
        repository = FakeTrackRepository()
        service = MusicService(repository)

        track_id = service.save_track(None)

        self.assertIsNone(track_id)
        self.assertEqual(repository.saved, [])


if __name__ == "__main__":
    unittest.main()
