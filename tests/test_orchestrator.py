import unittest

from core.orchestrator import Orchestrator


class FakeLibraryService:

    def sync_saved_tracks(self, spotify_client):
        return 57


class FakePlaylistService:

    def sync_playlists(self, spotify_client):
        return {
            "playlist_count": 15,
            "relation_count": 525
        }


class OrchestratorTest(unittest.TestCase):

    def test_sync_all_combines_results(self):
        orchestrator = Orchestrator(
            FakeLibraryService(),
            FakePlaylistService()
        )

        result = orchestrator.sync_all(object())

        self.assertEqual(result["saved_tracks"], 57)
        self.assertEqual(result["playlist_count"], 15)
        self.assertEqual(result["relation_count"], 525)


if __name__ == "__main__":
    unittest.main()
