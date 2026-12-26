import json
from dataclasses import dataclass
from typing import Any, Optional

from ai.agent_manager import AgentManager
from ai.context_builder import ContextBuilder
from ai.contracts import ChatMessage, GenerationRequest
from ai.exceptions import AIInvalidResponseError


@dataclass(frozen=True)
class MusicSuggestion:
    label: str
    confidence: float
    evidences: tuple[str, ...]
    is_hypothesis: bool = True


@dataclass(frozen=True)
class ArtistGroup:
    artist: str
    track_ids: tuple[str, ...]
    confidence: float
    evidences: tuple[str, ...]


@dataclass(frozen=True)
class AlbumGroup:
    album: str
    track_ids: tuple[str, ...]
    confidence: float
    evidences: tuple[str, ...]


@dataclass(frozen=True)
class PlaylistGroup:
    playlist_id: str
    name: str
    track_ids: tuple[str, ...]
    confidence: float
    evidences: tuple[str, ...]


@dataclass(frozen=True)
class MusicAnalysisResult:
    description: str
    tags: tuple[MusicSuggestion, ...]
    genres: tuple[MusicSuggestion, ...]
    artist_groups: tuple[ArtistGroup, ...]
    album_groups: tuple[AlbumGroup, ...]
    playlist_groups: tuple[PlaylistGroup, ...]
    confidence: float
    evidences: tuple[str, ...]


class MusicAnalyzer:

    def __init__(
        self,
        agent_manager: AgentManager,
        context_builder: ContextBuilder
    ):
        self.agent_manager = agent_manager
        self.context_builder = context_builder

    def analyze_tracks(
        self,
        track_ids: tuple[str, ...] | list[str],
        provider_name: Optional[str] = None,
        track_limit: int = 100
    ) -> MusicAnalysisResult:
        context = self.context_builder.build(
            track_limit=track_limit,
            track_ids=track_ids,
            playlist_ids=()
        )

        return self._analyze_context(context, provider_name)

    def analyze_playlist(
        self,
        playlist_id: str,
        provider_name: Optional[str] = None,
        track_limit: int = 100
    ) -> MusicAnalysisResult:
        context = self.context_builder.build(
            track_limit=track_limit,
            track_ids=(),
            playlist_ids=(playlist_id,)
        )

        return self._analyze_context(context, provider_name)

    def _analyze_context(
        self,
        context,
        provider_name: Optional[str]
    ) -> MusicAnalysisResult:
        if not context.tracks and not context.playlists:
            raise AIInvalidResponseError(
                "No hay datos musicales seleccionados para analizar."
            )

        prompt = (
            "Analizá únicamente los metadatos musicales proporcionados. "
            "No afirmes conocer características acústicas reales. "
            "Etiquetá cada resultado como hipótesis e indicá evidencias. "
            "Devolvé exclusivamente JSON válido con esta estructura exacta:\n"
            "{\n"
            "  \"description\": string,\n"
            "  \"tags\": [{\"label\": string, \"confidence\": number, \"evidences\": [string]}],\n"
            "  \"genres\": [{\"label\": string, \"confidence\": number, \"evidences\": [string]}],\n"
            "  \"artist_groups\": [{\"artist\": string, \"track_ids\": [string], \"confidence\": number, \"evidences\": [string]}],\n"
            "  \"album_groups\": [{\"album\": string, \"track_ids\": [string], \"confidence\": number, \"evidences\": [string]}],\n"
            "  \"playlist_groups\": [{\"playlist_id\": string, \"name\": string, \"track_ids\": [string], \"confidence\": number, \"evidences\": [string]}],\n"
            "  \"confidence\": number,\n"
            "  \"evidences\": [string]\n"
            "}\n"
            "Contexto conocido:\n"
            f"{json.dumps(self._serialize_context(context), ensure_ascii=False)}"
        )

        response = self.agent_manager.generate(
            GenerationRequest(
                messages=(
                    ChatMessage(
                        role="system",
                        content=(
                            "Eres un analista musical conservador. "
                            "Las recomendaciones son hipótesis, no hechos."
                        )
                    ),
                    ChatMessage(role="user", content=prompt)
                ),
                temperature=0.2,
                max_tokens=1200
            ),
            provider_name=provider_name
        )

        return self._parse_response(response.content)

    def _serialize_context(self, context):
        return {
            "tracks": [
                {
                    "id": track["id"],
                    "title": track["title"],
                    "artists": track["artists"],
                    "album": track["album"]
                }
                for track in context.tracks
            ],
            "playlists": [
                {
                    "id": playlist["id"],
                    "name": playlist["name"],
                    "description": playlist["description"],
                    "tracks_total": playlist["tracks_total"]
                }
                for playlist in context.playlists
            ]
        }

    def _parse_response(self, content: str) -> MusicAnalysisResult:
        try:
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError) as error:
            raise AIInvalidResponseError(
                "MusicAnalyzer recibió JSON inválido."
            ) from error

        if not isinstance(data, dict):
            raise AIInvalidResponseError(
                "MusicAnalyzer esperaba un objeto JSON."
            )

        required = (
            "description",
            "tags",
            "genres",
            "artist_groups",
            "album_groups",
            "playlist_groups",
            "confidence",
            "evidences"
        )

        if any(key not in data for key in required):
            raise AIInvalidResponseError(
                "MusicAnalyzer recibió una respuesta incompleta."
            )

        if not isinstance(data["description"], str):
            raise AIInvalidResponseError(
                "La descripción musical debe ser texto."
            )

        confidence = self._validate_confidence(data["confidence"])
        evidences = self._validate_string_list(data["evidences"])

        tags = self._parse_suggestions(data["tags"])
        genres = self._parse_suggestions(data["genres"])
        artist_groups = self._parse_artist_groups(data["artist_groups"])
        album_groups = self._parse_album_groups(data["album_groups"])
        playlist_groups = self._parse_playlist_groups(data["playlist_groups"])

        return MusicAnalysisResult(
            description=data["description"],
            tags=tags,
            genres=genres,
            artist_groups=artist_groups,
            album_groups=album_groups,
            playlist_groups=playlist_groups,
            confidence=confidence,
            evidences=evidences
        )

    def _parse_suggestions(self, value: Any) -> tuple[MusicSuggestion, ...]:
        if not isinstance(value, list):
            raise AIInvalidResponseError("Las sugerencias deben ser una lista.")

        suggestions = []

        for item in value:
            if not isinstance(item, dict):
                raise AIInvalidResponseError("Una sugerencia es inválida.")

            if not all(key in item for key in ("label", "confidence", "evidences")):
                raise AIInvalidResponseError("Una sugerencia está incompleta.")

            if not isinstance(item["label"], str):
                raise AIInvalidResponseError("La etiqueta debe ser texto.")

            suggestions.append(MusicSuggestion(
                label=item["label"],
                confidence=self._validate_confidence(item["confidence"]),
                evidences=self._validate_string_list(item["evidences"]),
                is_hypothesis=True
            ))

        return tuple(suggestions)

    def _parse_artist_groups(self, value: Any) -> tuple[ArtistGroup, ...]:
        if not isinstance(value, list):
            raise AIInvalidResponseError("Los grupos de artistas deben ser una lista.")

        groups = []

        for item in value:
            if not isinstance(item, dict):
                raise AIInvalidResponseError("Un grupo de artista es inválido.")

            if not all(key in item for key in ("artist", "track_ids", "confidence", "evidences")):
                raise AIInvalidResponseError("Un grupo de artista está incompleto.")

            groups.append(ArtistGroup(
                artist=item["artist"],
                track_ids=self._validate_string_tuple(item["track_ids"]),
                confidence=self._validate_confidence(item["confidence"]),
                evidences=self._validate_string_list(item["evidences"])
            ))

        return tuple(groups)

    def _parse_album_groups(self, value: Any) -> tuple[AlbumGroup, ...]:
        if not isinstance(value, list):
            raise AIInvalidResponseError("Los grupos de álbumes deben ser una lista.")

        groups = []

        for item in value:
            if not isinstance(item, dict):
                raise AIInvalidResponseError("Un grupo de álbum es inválido.")

            if not all(key in item for key in ("album", "track_ids", "confidence", "evidences")):
                raise AIInvalidResponseError("Un grupo de álbum está incompleto.")

            groups.append(AlbumGroup(
                album=item["album"],
                track_ids=self._validate_string_tuple(item["track_ids"]),
                confidence=self._validate_confidence(item["confidence"]),
                evidences=self._validate_string_list(item["evidences"])
            ))

        return tuple(groups)

    def _parse_playlist_groups(self, value: Any) -> tuple[PlaylistGroup, ...]:
        if not isinstance(value, list):
            raise AIInvalidResponseError("Los grupos de playlists deben ser una lista.")

        groups = []

        for item in value:
            if not isinstance(item, dict):
                raise AIInvalidResponseError("Un grupo de playlist es inválido.")

            if not all(key in item for key in ("playlist_id", "name", "track_ids", "confidence", "evidences")):
                raise AIInvalidResponseError("Un grupo de playlist está incompleto.")

            groups.append(PlaylistGroup(
                playlist_id=item["playlist_id"],
                name=item["name"],
                track_ids=self._validate_string_tuple(item["track_ids"]),
                confidence=self._validate_confidence(item["confidence"]),
                evidences=self._validate_string_list(item["evidences"])
            ))

        return tuple(groups)

    def _validate_confidence(self, value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AIInvalidResponseError("La confianza debe ser numérica.")

        confidence = float(value)

        if not 0.0 <= confidence <= 1.0:
            raise AIInvalidResponseError("La confianza debe estar entre 0 y 1.")

        return confidence

    def _validate_string_list(self, value: Any) -> tuple[str, ...]:
        if not isinstance(value, list):
            raise AIInvalidResponseError("Las evidencias deben ser una lista.")

        if not all(isinstance(item, str) for item in value):
            raise AIInvalidResponseError("Toda evidencia debe ser texto.")

        return tuple(value)

    def _validate_string_tuple(self, value: Any) -> tuple[str, ...]:
        if not isinstance(value, list):
            raise AIInvalidResponseError("Los IDs deben ser una lista.")

        if not all(isinstance(item, str) for item in value):
            raise AIInvalidResponseError("Todo ID debe ser texto.")

        return tuple(value)
