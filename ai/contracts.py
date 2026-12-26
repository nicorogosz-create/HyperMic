from dataclasses import dataclass, field
from typing import Any, Literal, Optional


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class GenerationRequest:
    messages: tuple[ChatMessage, ...]
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GenerationResponse:
    content: str
    model: Optional[str] = None
    finish_reason: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgentProposal:
    action: str
    parameters: dict[str, Any] = field(default_factory=dict)
    requires_authorization: bool = True
    reason: Optional[str] = None


@dataclass(frozen=True)
class MusicContext:
    tracks: tuple[dict[str, Any], ...] = ()
    playlists: tuple[dict[str, Any], ...] = ()
