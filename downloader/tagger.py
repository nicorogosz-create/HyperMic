import logging
from pathlib import Path

import requests
from mutagen import File as MutagenFile

from core.models.track import Track
from .errors import TagError


class Tagger:
    def __init__(self, cover_timeout: float = 10.0) -> None:
        self.cover_timeout = cover_timeout

    def tag(self, file_path: Path, track: Track) -> None:
        file_path = Path(file_path)
        if not file_path.is_file():
            raise TagError(f"No existe el archivo a etiquetar: {file_path}")

        try:
            suffix = file_path.suffix.lower()

            if suffix == ".wav":
                from mutagen.id3 import ID3, TIT2, TPE1, TALB, TRCK, TDRC

                try:
                    tags = ID3(file_path)
                except Exception:
                    tags = ID3()
                tags.delall("TIT2")
                tags.delall("TPE1")
                tags.delall("TALB")
                tags.delall("TRCK")
                tags.delall("TDRC")
                tags.add(TIT2(encoding=3, text=track.title))
                artist = ", ".join(track.artists)
                if artist:
                    tags.add(TPE1(encoding=3, text=artist))
                if track.album:
                    tags.add(TALB(encoding=3, text=track.album))
                if track.track_number:
                    tags.add(TRCK(encoding=3, text=str(track.track_number)))
                if track.year:
                    tags.add(TDRC(encoding=3, text=str(track.year)))
                tags.save(file_path)
            else:
                audio = MutagenFile(file_path, easy=True)
                if audio is None:
                    raise TagError(f"Mutagen no soporta el formato: {file_path.suffix}")

                if audio.tags is None:
                    audio.add_tags()

                artist = ", ".join(track.artists)
                audio.tags["title"] = [track.title]
                if artist:
                    audio.tags["artist"] = [artist]
                if track.album:
                    audio.tags["album"] = [track.album]
                if track.track_number:
                    audio.tags["tracknumber"] = [str(track.track_number)]
                if track.year:
                    audio.tags["date"] = [str(track.year)]
                audio.save()
        except TagError:
            raise
        except Exception as error:
            raise TagError(f"No se pudieron escribir los metadatos: {error}") from error

        if track.image_url:
            self._embed_cover(file_path, track.image_url)

    def _embed_cover(self, file_path: Path, image_url: str) -> None:
        try:
            response = requests.get(image_url, timeout=self.cover_timeout)
            response.raise_for_status()
            if not response.content:
                return

            mime = response.headers.get("Content-Type", "image/jpeg").split(";", 1)[0]
            suffix = file_path.suffix.lower()

            if suffix == ".mp3":
                from mutagen.id3 import APIC, ID3

                tags = ID3(file_path)
                tags.delall("APIC")
                tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=response.content))
                tags.save(file_path)
            elif suffix == ".flac":
                from mutagen.flac import Picture, FLAC

                picture = Picture()
                picture.type = 3
                picture.mime = mime
                picture.data = response.content
                audio = FLAC(file_path)
                audio.clear_pictures()
                audio.add_picture(picture)
                audio.save()
            elif suffix in {".m4a", ".mp4"}:
                from mutagen.mp4 import MP4, MP4Cover

                cover_format = MP4Cover.FORMAT_PNG if "png" in mime else MP4Cover.FORMAT_JPEG
                audio = MP4(file_path)
                audio.tags["covr"] = [MP4Cover(response.content, imageformat=cover_format)]
                audio.save()
        except Exception as error:
            logging.warning("No se pudo incrustar la portada en %s: %s", file_path, error)
