import json
import logging
import os
from hashlib import sha256
from pathlib import Path

from mutagen import File as MutagenFile


AUDIO_EXTENSIONS = {
    ".mp3", ".flac", ".wav", ".ogg", ".m4a",
    ".aac", ".opus", ".wma"
}


def local_library_path():
    root = os.environ.get("XDG_CONFIG_HOME")
    directory = Path(root).expanduser() if root else Path.home() / ".config"
    return directory / "HyperMic" / "local_library.json"


def _first(value):
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value or "")


class LocalLibrary:
    def __init__(self, path=None):
        self.path = Path(path) if path else local_library_path()

    def load(self):
        if not self.path.is_file():
            return {"tracks": {}, "links": {}}

        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"tracks": {}, "links": {}}

        if not isinstance(data, dict):
            return {"tracks": {}, "links": {}}
        data.setdefault("tracks", {})
        data.setdefault("links", {})
        return data

    def save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def scan_folder(self, folder_path):
        root = Path(folder_path).expanduser()
        if not root.is_dir():
            raise ValueError("La ruta seleccionada no es una carpeta válida.")

        data = self.load()
        tracks = data["tracks"]

        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in AUDIO_EXTENSIONS:
                continue

            absolute = str(path.resolve())
            track_id = sha256(absolute.encode("utf-8")).hexdigest()

            if track_id in tracks:
                continue

            metadata = self.read_metadata(path)
            tracks[track_id] = {
                "id": track_id,
                "path": absolute,
                **metadata,
            }

        self.save(data)
        return len(tracks)

    def read_metadata(self, path):
        path = Path(path)
        title = path.stem
        artist = "Desconocido"
        album = path.parent.name
        duration_ms = 0

        try:
            audio = MutagenFile(path, easy=True)
            if audio is not None:
                title = _first(audio.tags.get("title")) if audio.tags else ""
                artist = _first(audio.tags.get("artist")) if audio.tags else ""
                album = _first(audio.tags.get("album")) if audio.tags else ""
                title = title or path.stem
                artist = artist or "Desconocido"
                album = album or path.parent.name
                duration_ms = int(getattr(audio.info, "length", 0) * 1000)
        except Exception:
            pass

        return {
            "title": title,
            "artist": artist,
            "album": album,
            "duration_ms": duration_ms,
        }

    def refresh(self):
        data = self.load()
        available_ids = {
            track_id
            for track_id, track in data["tracks"].items()
            if Path(track["path"]).is_file()
        }
        data["tracks"] = {
            track_id: track
            for track_id, track in data["tracks"].items()
            if track_id in available_ids
        }
        data["links"] = {
            spotify_id: track_id
            for spotify_id, track_id in data["links"].items()
            if track_id in available_ids
        }
        self.save(data)
        return len(data["tracks"])

    def get_tracks(self):
        data = self.load()
        return [
            track
            for track in data["tracks"].values()
            if Path(track["path"]).is_file()
        ]

    def get_track(self, track_id):
        if not track_id:
            return None
        if track_id.startswith("local:"):
            track_id = track_id.split(":", 1)[1]

        data = self.load()
        track = data["tracks"].get(track_id)
        if not track or not Path(track["path"]).is_file():
            return None
        return track

    def link(self, spotify_id: str, local_path: Path):
        path = Path(local_path).expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"El archivo local no existe: {path}")

        track_id = sha256(str(path).encode("utf-8")).hexdigest()
        metadata = self.read_metadata(path)

        data = self.load()
        previous_track_id = data["links"].get(spotify_id)
        data["tracks"][track_id] = {
            "id": track_id,
            "path": str(path),
            **metadata,
        }

        if previous_track_id and previous_track_id != track_id:
            logging.info("Vínculo reemplazado para %s: %s -> %s", spotify_id, previous_track_id, track_id)

        data["links"][spotify_id] = track_id
        self.save(data)

    def link_spotify_track(self, spotify_id, local_track_id):
        if not spotify_id or not local_track_id:
            raise ValueError("Faltan el identificador Spotify y el archivo local.")

        data = self.load()
        if local_track_id not in data["tracks"]:
            raise ValueError("El archivo local seleccionado no existe.")

        data["links"][spotify_id] = local_track_id
        self.save(data)

    def unlink_spotify_track(self, spotify_id):
        data = self.load()
        data["links"].pop(spotify_id, None)
        self.save(data)

    def get_link(self, spotify_id):
        data = self.load()
        track_id = data["links"].get(spotify_id)
        if not track_id:
            return None
        track = data["tracks"].get(track_id)
        if not track or not Path(track["path"]).is_file():
            return None
        return track

    def get_missing_link_ids(self, spotify_ids):
        data = self.load()
        return [
            spotify_id
            for spotify_id in spotify_ids
            if spotify_id not in data["links"]
        ]
