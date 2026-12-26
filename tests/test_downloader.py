import tempfile
import unittest
import wave
from pathlib import Path

from core.local_library import LocalLibrary
from core.models.track import Track
from downloader.tagger import Tagger
from downloader.youtube_matcher import YouTubeMatcher


class DownloaderTest(unittest.TestCase):

    def test_matcher_scores_official_title_above_cover(self):
        track = Track(
            title="Midnight City",
            artists=["M83"],
            duration_ms=244000,
            spotify_id="spotify-track",
        )
        matcher = YouTubeMatcher(max_results=5)

        result = matcher.score_candidates(track, [
            {
                "id": "cover",
                "title": "Midnight City cover",
                "channel": "Random Channel",
                "duration": 244,
                "url": "https://youtube.com/watch?v=cover",
            },
            {
                "id": "official",
                "title": "M83 - Midnight City (Official Video)",
                "channel": "M83 Official",
                "duration": 246,
                "url": "https://youtube.com/watch?v=official",
            },
        ])

        self.assertIn("official", result.video_url)

    def test_tagger_writes_metadata_to_wave(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "song.wav"
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\0\0" * 800)

            track = Track(
                title="Local Song",
                artists=["Local Artist"],
                album="Local Album",
                track_number=3,
                year=2024,
                spotify_id="spotify-track",
            )

            Tagger().tag(path, track)

    def test_local_library_link_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "song.mp3"
            path.touch()
            library = LocalLibrary(Path(folder) / "library.json")

            library.link("spotify-track", path)
            library.link("spotify-track", path)

            data = library.load()
            track_id = library.get_link("spotify-track")["id"]
            self.assertEqual(track_id, data["links"]["spotify-track"])


if __name__ == "__main__":
    unittest.main()
