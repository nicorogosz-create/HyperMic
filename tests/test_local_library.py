import tempfile
import unittest
from pathlib import Path

from core.local_library import LocalLibrary


class LocalLibraryTest(unittest.TestCase):

    def test_scan_link_and_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Artist - Song.mp3"
            path.touch()

            library = LocalLibrary(Path(folder) / "local_library.json")
            count = library.scan_folder(folder)
            tracks = library.get_tracks()

            self.assertEqual(count, 1)
            self.assertEqual(len(tracks), 1)

            track_id = tracks[0]["id"]
            library.link_spotify_track("spotify-track", track_id)

            self.assertEqual(library.get_link("spotify-track")["id"], track_id)

            path.unlink()
            library.refresh()
            self.assertIsNone(library.get_link("spotify-track"))
            self.assertEqual(library.get_tracks(), [])


if __name__ == "__main__":
    unittest.main()
