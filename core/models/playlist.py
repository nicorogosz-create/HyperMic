from dataclasses import dataclass
from typing import Optional


@dataclass
class Playlist:
    spotify_id: str
    name: str
    id: Optional[int] = None
    description: Optional[str] = None
    owner_name: Optional[str] = None
    tracks_total: int = 0
    spotify_url: Optional[str] = None
