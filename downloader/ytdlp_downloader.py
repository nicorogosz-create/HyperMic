import shutil
import subprocess
from pathlib import Path

from core.models.track import Track
from .errors import DownloadError
from .youtube_matcher import MatchResult


class YtDlpDownloader:
    def __init__(self, output_dir: Path, audio_format: str = "mp3") -> None:
        executable = shutil.which("yt-dlp")
        if not executable:
            raise DownloadError("yt-dlp no está instalado o no está disponible en PATH.")

        if not audio_format.strip():
            raise DownloadError("El formato de audio no puede estar vacío.")

        self.executable = executable
        self.output_dir = Path(output_dir).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.audio_format = audio_format.lower()

    def download(self, match: MatchResult, track: Track) -> Path:
        template = str(self.output_dir / "%(title)s.%(ext)s")
        command = [
            self.executable,
            "-x",
            "--audio-format",
            self.audio_format,
            "--audio-quality",
            "0",
            "--no-playlist",
            "--no-progress",
            "--no-overwrites",
            "--no-post-overwrites",
            "-o",
            template,
            "--print",
            "after_move:filepath",
            match.video_url,
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
            )
        except subprocess.TimeoutExpired as error:
            raise DownloadError("La descarga excedió el tiempo permitido.") from error
        except subprocess.CalledProcessError as error:
            stderr = (error.stderr or "").strip()
            if "already been downloaded" in stderr.lower() or "existing file" in stderr.lower():
                raise DownloadError("file exists: el archivo ya existe y no se sobrescribirá.") from error
            detail = stderr or f"yt-dlp terminó con código {error.returncode}."
            raise DownloadError(detail) from error

        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if not lines:
            raise DownloadError("yt-dlp no devolvió la ruta final del archivo descargado.")

        path = Path(lines[-1]).expanduser()
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        if not path.is_file():
            raise DownloadError(f"El archivo descargado no existe: {path}")

        return path
