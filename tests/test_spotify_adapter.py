import unittest

from spotify.adapter import SpotifyAdapter


class FakeSpotifyClient:

    def get_saved_tracks(self):
        return [
            {"track": {
                "id": "track-1",
                "name": "Current Track",
                "artists": [{"name": "Artist A"}],
                "album": {"name": "Album A"},
                "duration_ms": 180000,
                "external_urls": {"spotify": "https://open.spotify.com/track/track-1"}
            }},
            {"track": None}
        ]

    def get_playlists(self):
        return [{
            "id": "playlist-1",
            "name": "Alternative Owner",
            "owner": {"id": "owner-id", "display_name": None},
            "tracks": {"total": 2}
        }]

    def get_playlist_items(self, playlist_id):
        return [
            {"item": {
                "id": "track-1",
                "name": "Current Item",
                "artists": [{"name": "Artist A"}],
                "album": {"name": "Album A"},
                "episode": False,
                "type": "track"
            }, "added_at": "2026-12-26T12:00:00Z"},
            {"track": {
                "id": "track-2",
                "name": "Alternative Track",
                "artists": [{"name": "Artist B"}],
                "album": {"name": "Album B"},
                "episode": False,
                "type": "track"
            }, "added_at": "2026-12-26T12:01:00Z"},
            {"item": {
                "id": "episode-1",
                "name": "Podcast Episode",
                "episode": True,
                "type": "episode"
            }}
        ]


class SpotifyAdapterTest(unittest.TestCase):

    def test_normalizes_current_and_alternative_responses(self):
        adapter = SpotifyAdapter(FakeSpotifyClient())

        tracks = adapter.get_saved_tracks()
        playlists = adapter.get_playlists()
        entries = adapter.get_playlist_entries("playlist-1")

        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].title, "Current Track")
        self.assertEqual(tracks[0].source, "spotify")

        self.assertEqual(len(playlists), 1)
        self.assertEqual(playlists[0].owner_name, "owner-id")

        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].track.title, "Current Item")
        self.assertEqual(entries[0].position, 1)
        self.assertEqual(entries[1].track.title, "Alternative Track")
        self.assertEqual(entries[1].position, 2)


if __name__ == "__main__":
    unittest.main()
