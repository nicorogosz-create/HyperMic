from core.models.playlist import Playlist
from core.models.playlist_entry import PlaylistEntry
from core.models.track import Track


class SpotifyAdapter:

    def __init__(self, client):
        self.client = client

    def normalize_track(self, spotify_track):
        if not spotify_track or not spotify_track.get("id"):
            return None

        if spotify_track.get("episode"):
            return None

        if spotify_track.get("type") == "episode":
            return None

        album_data = spotify_track.get("album", {})
        release_date = album_data.get("release_date")
        year = None
        if release_date:
            try:
                year = int(str(release_date).split("-", 1)[0])
            except (TypeError, ValueError):
                year = None

        images = album_data.get("images") or []
        image_url = images[0].get("url") if images else None

        return Track(
            spotify_id=spotify_track["id"],
            title=spotify_track["name"],
            artists=[
                artist["name"]
                for artist in spotify_track.get("artists", [])
                if artist.get("name")
            ],
            album=album_data.get("name"),
            duration_ms=spotify_track.get("duration_ms"),
            spotify_url=spotify_track.get("external_urls", {}).get("spotify"),
            source="spotify",
            track_number=spotify_track.get("track_number"),
            year=year,
            image_url=image_url,
        )

    def get_saved_tracks(self):
        tracks = []

        for item in self.client.get_saved_tracks():
            track = self.normalize_track(item.get("track"))

            if track is not None:
                tracks.append(track)

        return tracks

    def normalize_playlist(self, spotify_playlist):
        return Playlist(
            spotify_id=spotify_playlist["id"],
            name=spotify_playlist["name"],
            description=spotify_playlist.get("description"),
            owner_name=(
                spotify_playlist.get("owner", {}).get("display_name")
                or spotify_playlist.get("owner", {}).get("id")
            ),
            tracks_total=spotify_playlist.get("tracks", {}).get("total", 0),
            spotify_url=spotify_playlist.get("external_urls", {}).get("spotify")
        )

    def get_playlists(self):
        return [
            self.normalize_playlist(playlist)
            for playlist in self.client.get_playlists()
        ]

    def normalize_playlist_entry(self, item, position):
        spotify_track = item.get("item") or item.get("track")
        track = self.normalize_track(spotify_track)

        if track is None:
            return None

        return PlaylistEntry(
            track=track,
            position=position,
            added_at=item.get("added_at")
        )

    def close(self):
        if hasattr(self.client, "close"):
            self.client.close()

    def get_playlist_entries(self, playlist_id):
        entries = []

        for position, item in enumerate(
            self.client.get_playlist_items(playlist_id),
            start=1
        ):
            entry = self.normalize_playlist_entry(item, position)

            if entry is not None:
                entries.append(entry)

        return entries
