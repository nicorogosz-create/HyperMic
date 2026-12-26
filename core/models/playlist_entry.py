from dataclasses import dataclass
from typing import Optional

from core.models.track import Track


@dataclass
class PlaylistEntry:
    track: Track
    position: int
    added_at: Optional[str] = None
