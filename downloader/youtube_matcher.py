import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
import re

import yt_dlp

from core.models.track import Track
from .errors import MatchError


@dataclass(frozen=True)
class MatchResult:
    video_url: str
    title: str
    channel: str
    duration: float | None
    score: float
    candidates: tuple[dict, ...]


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.casefold()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


class YouTubeMatcher:
    def __init__(self, max_results: int = 5) -> None:
        if max_results < 1:
            raise ValueError("max_results debe ser mayor que cero.")
        self.max_results = max_results

    def find_best(self, track: Track) -> MatchResult:
        """
        Puntúa candidatos por similitud normalizada del título (peso principal),
        presencia del artista, cercanía de duración y señales negativas.
        Penaliza fuertemente cover, karaoke, nightcore, reaction, tutorial,
        8d audio, slowed y reverb, salvo que el título original lo indique.
        Penaliza remix/live salvo indicación del track original.
        """
        artist = " ".join(track.artists)
        query = f"{track.title} {artist}".strip()

        with yt_dlp.YoutubeDL({
            "quiet": True,
            "extract_flat": True,
            "skip_download": True,
        }) as ydl:
            data = ydl.extract_info(
                f"ytsearch{self.max_results}:{query}",
                download=False,
            )

        entries = data.get("entries", []) if isinstance(data, dict) else []
        candidates = [entry for entry in entries if isinstance(entry, dict)]
        if not candidates:
            raise MatchError(f"No se encontraron candidatos para '{track.title}'.")

        return self.score_candidates(track, candidates)

    def score_candidates(self, track: Track, candidates: list[dict]) -> MatchResult:
        if not candidates:
            raise MatchError("No se proporcionaron candidatos para puntuar.")

        original_title = normalize_text(track.title)
        original_words = set(original_title.split())
        artist = " ".join(track.artists)
        target_artist = normalize_text(artist)
        target_duration = track.duration_ms / 1000 if track.duration_ms else None

        scored = []
        for entry in candidates:
            title = str(entry.get("title") or "")
            channel = str(entry.get("channel") or entry.get("uploader") or "")
            duration = entry.get("duration")
            try:
                duration = float(duration) if duration is not None else None
            except (TypeError, ValueError):
                duration = None

            normalized_title = normalize_text(title)
            score = 0.72 * SequenceMatcher(None, original_title, normalized_title).ratio()

            if target_artist and (target_artist in normalized_title or target_artist in normalize_text(channel)):
                score += 0.14

            if target_duration and duration:
                difference = abs(duration - target_duration) / target_duration
                if difference <= 0.10:
                    score += 0.14
                elif difference > 0.20:
                    score -= 0.25

            negative_terms = (
                "cover", "karaoke", "nightcore", "reaction", "tutorial",
                "8d audio", "slowed", "reverb",
            )
            for term in negative_terms:
                if term in normalized_title and term not in original_words:
                    score -= 0.35

            if "remix" in normalized_title and "remix" not in original_words:
                score -= 0.18
            if "live" in normalized_title and "live" not in original_words:
                score -= 0.18

            score = max(0.0, min(1.0, round(score, 4)))
            candidate = dict(entry)
            candidate["_score"] = score
            scored.append((score, candidate, title, channel, duration))

        scored.sort(key=lambda item: item[0], reverse=True)
        score, candidate, title, channel, duration = scored[0]
        video_url = str(candidate.get("url") or candidate.get("webpage_url") or "")
        if not video_url:
            video_id = candidate.get("id")
            video_url = f"https://www.youtube.com/watch?v={video_id}" if video_id else ""
        if not video_url:
            raise MatchError("El mejor candidato no tiene URL reproducible.")

        return MatchResult(
            video_url=video_url,
            title=title,
            channel=channel,
            duration=duration,
            score=score,
            candidates=tuple(candidate for _, candidate, _, _, _ in scored),
        )
