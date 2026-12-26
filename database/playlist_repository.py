import json
from contextlib import closing

from core.models.playlist import Playlist


class PlaylistRepository:

    def __init__(self, database):
        self.database = database

    def save(self, playlist: Playlist):
        with closing(self.database.connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO playlists (
                        spotify_id,
                        name,
                        description,
                        owner_name,
                        tracks_total,
                        spotify_url
                    )
                    VALUES (?, ?, ?, ?, ?, ?)

                    ON CONFLICT(spotify_id) DO UPDATE SET
                        name = excluded.name,
                        description = excluded.description,
                        owner_name = excluded.owner_name,
                        tracks_total = excluded.tracks_total,
                        spotify_url = excluded.spotify_url,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (
                        playlist.spotify_id,
                        playlist.name,
                        playlist.description,
                        playlist.owner_name,
                        playlist.tracks_total,
                        playlist.spotify_url
                    )
                )

                result = connection.execute(
                    "SELECT id FROM playlists WHERE spotify_id = ?",
                    (playlist.spotify_id,)
                ).fetchone()

                return result["id"]

    def get_all(self):
        with closing(self.database.connect()) as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM playlists
                ORDER BY name COLLATE NOCASE
                """
            ).fetchall()

        return [dict(row) for row in rows]

    def count(self):
        with closing(self.database.connect()) as connection:
            result = connection.execute(
                "SELECT COUNT(*) FROM playlists"
            ).fetchone()

        return result[0]

    def add_track(self, playlist_id, track_id, position, added_at=None):
        with closing(self.database.connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO playlist_tracks (
                        playlist_id,
                        track_id,
                        position,
                        added_at
                    )
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(playlist_id, position) DO UPDATE SET
                        track_id = excluded.track_id,
                        added_at = excluded.added_at
                    """,
                    (playlist_id, track_id, position, added_at)
                )

    def clear_tracks(self, playlist_id):
        with closing(self.database.connect()) as connection:
            with connection:
                connection.execute(
                    "DELETE FROM playlist_tracks WHERE playlist_id = ?",
                    (playlist_id,)
                )

    def relation_count(self):
        with closing(self.database.connect()) as connection:
            result = connection.execute(
                "SELECT COUNT(*) FROM playlist_tracks"
            ).fetchone()

        return result[0]

    def get_tracks(self, playlist_id):
        with closing(self.database.connect()) as connection:
            rows = connection.execute(
                """
                SELECT pt.position,
                       t.title,
                       t.artists,
                       t.album,
                       t.spotify_id
                FROM playlist_tracks pt
                JOIN tracks t ON t.id = pt.track_id
                WHERE pt.playlist_id = ?
                ORDER BY pt.position
                """,
                (playlist_id,),
            ).fetchall()

        return [
            {
                "position": row["position"],
                "title": row["title"],
                "artists": ", ".join(json.loads(row["artists"])),
                "album": row["album"] or "-",
                "spotify_id": row["spotify_id"],
            }
            for row in rows
        ]

    def replace_tracks(self, playlist_id, tracks):
        """Replace a playlist's track relations atomically."""
        with closing(self.database.connect()) as connection:
            with connection:
                connection.execute(
                    "DELETE FROM playlist_tracks WHERE playlist_id = ?",
                    (playlist_id,)
                )

                connection.executemany(
                    """
                    INSERT INTO playlist_tracks (
                        playlist_id,
                        track_id,
                        position,
                        added_at
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (
                            playlist_id,
                            track_id,
                            position,
                            added_at
                        )
                        for track_id, position, added_at in tracks
                    ]
                )
