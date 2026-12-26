from hashlib import sha256
from pathlib import Path


class LibraryService:

    def __init__(self, track_repository, music_service):
        self.track_repository = track_repository
        self.music_service = music_service

    def get_all(self):
        return self.track_repository.get_all()

    def count(self):
        return self.track_repository.count()

    def sync_saved_tracks(self, music_source):
        tracks = music_source.get_saved_tracks()
        saved = 0

        for track in tracks:
            if self.music_service.save_track(track) is not None:
                saved += 1

        return saved

    def import_local_folder(self, folder_path):
        root = Path(folder_path)
        if not root.is_dir():
            raise ValueError("La ruta seleccionada no es una carpeta válida.")

        from core.models.track import Track

        extensions = {
            ".mp3", ".flac", ".wav", ".ogg", ".m4a",
            ".aac", ".opus", ".wma"
        }
        imported = 0

        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in extensions:
                continue

            identity = sha256(str(path.resolve()).encode("utf-8")).hexdigest()
            stem = path.stem.strip()

            if " - " in stem:
                artists_text, title = stem.split(" - ", 1)
                artists = [name.strip() for name in artists_text.split(";") if name.strip()]
                title = title.strip() or stem
            else:
                artists = ["Desconocido"]
                title = stem

            album = path.parent.name if path.parent != root else "Sin álbum"

            track = Track(
                spotify_id=f"local:{identity}",
                title=title,
                artists=artists,
                album=album,
                duration_ms=None,
                spotify_url=None,
                source="local",
            )

            if self.music_service.save_track(track) is not None:
                imported += 1

        return imported
