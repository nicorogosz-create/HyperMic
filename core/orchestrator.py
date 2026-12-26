class Orchestrator:

    def __init__(self, library_service, playlist_service):
        self.library_service = library_service
        self.playlist_service = playlist_service

    def sync_all(self, music_source):
        saved_tracks = self.library_service.sync_saved_tracks(music_source)
        playlist_summary = self.playlist_service.sync_playlists(music_source)

        return {
            "saved_tracks": saved_tracks,
            "playlist_count": playlist_summary["playlist_count"],
            "relation_count": playlist_summary["relation_count"]
        }
