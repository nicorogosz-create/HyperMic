from pathlib import Path

from PySide6.QtCore import QThread, Signal

from downloader.errors import DownloadError, MatchError, TagError
from downloader.orchestrator import DownloadOrchestrator
from downloader.tagger import Tagger
from downloader.youtube_matcher import YouTubeMatcher
from downloader.ytdlp_downloader import YtDlpDownloader


class DownloadWorker(QThread):
    progress = Signal(int)
    finished = Signal(object)
    failed = Signal(str)
    track_finished = Signal(str, str)
    track_failed = Signal(str, str)

    def __init__(
        self,
        tracks,
        local_library,
        download_dir,
        audio_format="mp3",
        max_search_results=5,
    ):
        super().__init__()
        self.tracks = list(tracks)
        self.local_library = local_library
        self.download_dir = download_dir
        self.audio_format = audio_format
        self.max_search_results = max_search_results

    def run(self):
        downloaded = []
        failed = []

        try:
            downloader = YtDlpDownloader(
                Path(self.download_dir).expanduser(),
                self.audio_format,
            )
            orchestrator = DownloadOrchestrator(
                YouTubeMatcher(self.max_search_results),
                downloader,
                Tagger(),
                self.local_library,
            )

            for index, track in enumerate(self.tracks, start=1):
                try:
                    path = orchestrator.download_track(track)
                    downloaded.append(str(path))
                    self.track_finished.emit(track.title, str(path))
                except (DownloadError, MatchError, TagError, ValueError) as error:
                    failed.append((track.title, str(error)))
                    self.track_failed.emit(track.title, str(error))
                except Exception as error:
                    failed.append((track.title, f"{type(error).__name__}: {error}"))
                    self.track_failed.emit(track.title, f"{type(error).__name__}: {error}")

                self.progress.emit(int(index * 100 / len(self.tracks)))

            self.finished.emit({"downloaded": downloaded, "failed": failed})
        except DownloadError as error:
            self.failed.emit(str(error))
        except Exception as error:
            self.failed.emit(f"{type(error).__name__}: {error}")
