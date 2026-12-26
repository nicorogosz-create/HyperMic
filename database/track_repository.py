
import json
from contextlib import closing

from core.models.track import Track


class TrackRepository:

    def __init__(self, database):
        self.database = database

    def save(self, track: Track):
        artists_json = json.dumps(track.artists, ensure_ascii=False)

        with closing(self.database.connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO tracks (
                        spotify_id,
                        title,
                        artists,
                        album,
                        duration_ms,
                        spotify_url,
                        source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)

                    ON CONFLICT(spotify_id) DO UPDATE SET
                        title = excluded.title,
                        artists = excluded.artists,
                        album = excluded.album,
                        duration_ms = excluded.duration_ms,
                        spotify_url = excluded.spotify_url,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (
                        track.spotify_id,
                        track.title,
                        artists_json,
                        track.album,
                        track.duration_ms,
                        track.spotify_url,
                        track.source
                    )
                )

                result = connection.execute(
                    "SELECT id FROM tracks WHERE spotify_id = ?",
                    (track.spotify_id,)
                ).fetchone()

                return result["id"]

    def get_all(self):
        with closing(self.database.connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM tracks ORDER BY title"
            ).fetchall()

        return [
            Track(
                id=row["id"],
                spotify_id=row["spotify_id"],
                title=row["title"],
                artists=json.loads(row["artists"]),
                album=row["album"],
                duration_ms=row["duration_ms"],
                spotify_url=row["spotify_url"],
                source=row["source"]
            )
            for row in rows
        ]

    def count(self):
        with closing(self.database.connect()) as connection:
            result = connection.execute(
                "SELECT COUNT(*) FROM tracks"
            ).fetchone()

        return result[0]
