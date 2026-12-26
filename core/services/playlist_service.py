class PlaylistService:

    def __init__(self, playlist_repository, music_service):
        self.playlist_repository = playlist_repository
        self.music_service = music_service

    def get_all(self):
        return self.playlist_repository.get_all()

    def count(self):
        return self.playlist_repository.count()

    def relation_count(self):
        return self.playlist_repository.relation_count()

    def get_tracks(self, playlist_id):
        return self.playlist_repository.get_tracks(playlist_id)

    def sync_playlists(self, music_source):
        playlists = music_source.get_playlists()
        relation_count = 0

        for playlist in playlists:
            playlist_id = self.playlist_repository.save(playlist)
            entries = music_source.get_playlist_entries(playlist.spotify_id)
            relations = []

            for entry in entries:
                track_id = self.music_service.save_track(entry.track)

                if track_id is not None:
                    relations.append((
                        track_id,
                        entry.position,
                        entry.added_at
                    ))

            self.playlist_repository.replace_tracks(playlist_id, relations)
            relation_count += len(relations)

        return {
            "playlist_count": len(playlists),
            "relation_count": relation_count
        }
