from ai.contracts import MusicContext


class ContextBuilder:

    def __init__(self, library_service, playlist_service):
        self.library_service = library_service
        self.playlist_service = playlist_service

    def build(
        self,
        track_limit: int = 100,
        track_ids: tuple[str, ...] | list[str] | None = None,
        playlist_ids: tuple[str, ...] | list[str] | None = None
    ) -> MusicContext:
        if track_limit < 1:
            raise ValueError("El límite de contexto debe ser mayor que cero.")

        selected_track_ids = set(track_ids or ())
        selected_playlist_ids = set(playlist_ids or ())

        selected_tracks = [
            track
            for track in self.library_service.get_all()
            if track.source == "local"
        ]

        if selected_track_ids:
            selected_tracks = [
                track
                for track in selected_tracks
                if track.spotify_id in selected_track_ids
            ]

        if selected_playlist_ids:
            playlist_track_ids = set()

            for playlist_id in selected_playlist_ids:
                get_tracks = getattr(self.playlist_service, "get_tracks", None)
                if get_tracks is None:
                    continue

                for entry in get_tracks(playlist_id):
                    if entry.get("spotify_id"):
                        playlist_track_ids.add(entry["spotify_id"])

            selected_tracks = [
                track
                for track in selected_tracks
                if track.spotify_id in playlist_track_ids
            ]

        tracks = tuple(
            {
                "id": track.spotify_id,
                "title": track.title,
                "artists": tuple(track.artists),
                "album": track.album,
                "duration_ms": track.duration_ms,
                "source": track.source
            }
            for track in selected_tracks[:track_limit]
        )

        selected_playlists = self.playlist_service.get_all()

        if selected_playlist_ids:
            selected_playlists = [
                playlist
                for playlist in selected_playlists
                if playlist["spotify_id"] in selected_playlist_ids
            ]

        playlists = tuple(
            {
                "id": playlist["spotify_id"],
                "name": playlist["name"],
                "description": playlist["description"],
                "owner_name": playlist["owner_name"],
                "tracks_total": playlist["tracks_total"]
            }
            for playlist in selected_playlists
        )

        return MusicContext(
            tracks=tracks,
            playlists=()
        )
