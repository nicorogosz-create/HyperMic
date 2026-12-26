
from dataclasses import dataclass
from typing import Optional


@dataclass
class Track:
    title: str
    artists: list[str]

    id: Optional[int] = None
    spotify_id: Optional[str] = None
    album: Optional[str] = None
    duration_ms: Optional[int] = None
    spotify_url: Optional[str] = None
    source: str = "unknown"
    track_number: Optional[int] = None
    year: Optional[int] = None
    image_url: Optional[str] = None

    @property
    def artist(self) -> str:
        return ", ".join(self.artists)
