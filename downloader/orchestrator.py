from pathlib import Path

from core.local_library import LocalLibrary
from core.models.track import Track
from .tagger import Tagger
from .youtube_matcher import YouTubeMatcher
from .ytdlp_downloader import YtDlpDownloader


class DownloadOrchestrator:
    def __init__(
        self,
        matcher: YouTubeMatcher,
        downloader: YtDlpDownloader,
        tagger: Tagger,
        local_library: LocalLibrary,
    ) -> None:
        self.matcher = matcher
        self.downloader = downloader
        self.tagger = tagger
        self.local_library = local_library

    def download_track(self, track: Track) -> Path:
        match = self.matcher.find_best(track)
        file_path = self.downloader.download(match, track)
        self.tagger.tag(file_path, track)

        if not track.spotify_id:
            raise ValueError("La pista descargada no tiene identificador Spotify.")

        self.local_library.link(track.spotify_id, file_path)
        return file_path
