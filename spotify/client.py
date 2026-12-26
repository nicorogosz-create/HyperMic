
import requests


class SpotifyClient:
    BASE_URL = "https://api.spotify.com/v1"

    def __init__(self, access_token):
        if not access_token:
            raise ValueError("Se necesita un access token.")

        self.session = requests.Session()

        self.session.headers.update({
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        })

    def get(self, endpoint, params=None):
        """Realiza una petición GET a Spotify."""

        url = f"{self.BASE_URL}{endpoint}"

        response = self.session.get(
            url,
            params=params,
            timeout=20
        )

        if response.status_code == 401:
            raise RuntimeError(
                "Token inválido o expirado. Hay que volver a autenticar."
            )

        if response.status_code == 403:
            raise RuntimeError(
                "Spotify rechazó el acceso. Revisá los permisos."
            )

        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "desconocido")
            raise RuntimeError(
                f"Límite de solicitudes alcanzado. Reintentar después de "
                f"{retry_after} segundos."
            )

        response.raise_for_status()

        return response.json()

    def get_saved_tracks(self, limit=50):
        """
        Obtiene las canciones guardadas.
        Recorre las páginas y devuelve los elementos originales.
        """

        if not 1 <= limit <= 50:
            raise ValueError("El límite debe estar entre 1 y 50.")

        tracks = []
        offset = 0

        while True:
            data = self.get(
                "/me/tracks",
                params={
                    "limit": limit,
                    "offset": offset
                }
            )

            items = data.get("items", [])

            tracks.extend(items)

            print(
                f"[SPOTIFY] Recuperadas {len(tracks)} "
                f"de {data.get('total', '?')} canciones..."
            )

            if not data.get("next") or not items:
                break

            offset += len(items)

        return tracks

    def get_playlists(self):
        """Obtiene todas las playlists del usuario."""

        playlists = []
        offset = 0
        limit = 50

        while True:
            data = self.get(
                "/me/playlists",
                params={
                    "limit": limit,
                    "offset": offset
                }
            )

            batch = data.get("items", [])
            playlists.extend(batch)

            total = data.get("total", 0)

            print(
                f"[SPOTIFY] Playlists recuperadas: "
                f"{len(playlists)} de {total}"
            )

            if not batch or len(playlists) >= total:
                break

            offset += len(batch)

        return playlists

    def get_playlist_items(self, playlist_id):
        """Obtiene las canciones de una playlist."""

        tracks = []
        offset = 0
        limit = 100

        while True:
            data = self.get(
                f"/playlists/{playlist_id}/items",
                params={
                    "limit": limit,
                    "offset": offset
                }
            )

            batch = data.get("items", [])
            tracks.extend(batch)

            total = data.get("total", 0)

            print(
                f"[SPOTIFY] Canciones recuperadas: "
                f"{len(tracks)} de {total}"
            )

            if not batch or len(tracks) >= total:
                break

            offset += len(batch)

        return tracks

    def close(self):
        """Cierra la sesión HTTP."""
        self.session.close()
