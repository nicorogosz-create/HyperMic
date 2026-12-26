import tempfile
import unittest
from pathlib import Path

from core.models.track import Track
from core.services.music_service import MusicService
from core.services.library_service import LibraryService


class FakeTrackRepository:

    def __init__(self):
        self.saved = []

    def save(self, track):
        self.saved.append(track)
        return len(self.saved)

    def get_all(self):
        return list(self.saved)

    def count(self):
        return len(self.saved)


class FakeMusicSource:

    def get_saved_tracks(self):
        return [Track(
            spotify_id="track-1",
            title="Test Song",
            artists=["Test Artist"],
            album="Test Album",
            source="spotify"
        )]


class LibraryServiceTest(unittest.TestCase):

    def test_sync_saved_tracks_and_queries(self):
        repository = FakeTrackRepository()
        service = LibraryService(
            repository,
            MusicService(repository)
        )

        saved = service.sync_saved_tracks(FakeMusicSource())

        self.assertEqual(saved, 1)
        self.assertEqual(service.count(), 1)
        self.assertEqual(len(service.get_all()), 1)
        self.assertIsInstance(service.get_all()[0], Track)

    def test_import_local_folder_creates_local_tracks(self):
        repository = FakeTrackRepository()
        service = LibraryService(
            repository,
            MusicService(repository)
        )

        with tempfile.TemporaryDirectory() as temp_folder:
            album_folder = Path(temp_folder) / "Album Uno"
            album_folder.mkdir()
            (album_folder / "Artista - Canción.mp3").touch()

            imported = service.import_local_folder(temp_folder)

        self.assertEqual(imported, 1)
        track = repository.saved[0]
        self.assertEqual(track.source, "local")
        self.assertEqual(track.title, "Canción")
        self.assertEqual(track.artists, ["Artista"])
        self.assertEqual(track.album, "Album Uno")


if __name__ == "__main__":
    unittest.main()
