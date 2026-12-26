
from ai.agent_manager import AgentManager
from ai.agents.music_analyzer import MusicAnalyzer
from ai.context_builder import ContextBuilder
from ai.providers.ollama_provider import OllamaProvider
from core.orchestrator import Orchestrator
from core.services.library_service import LibraryService
from core.services.music_service import MusicService
from core.services.playlist_service import PlaylistService
from database.connection import Database
from database.playlist_repository import PlaylistRepository
from database.track_repository import TrackRepository
from desktop.app import create_app


def main():
    database = Database("data/hypermic.sqlite3")
    database.initialize()

    track_repository = TrackRepository(database)
    playlist_repository = PlaylistRepository(database)
    music_service = MusicService(track_repository)
    library_service = LibraryService(track_repository, music_service)
    playlist_service = PlaylistService(playlist_repository, music_service)
    orchestrator = Orchestrator(library_service, playlist_service)

    agent_manager = AgentManager()
    ollama = OllamaProvider(
        model="qwen2.5:3b-instruct-q4_K_M",
        base_url="http://127.0.0.1:11434",
        timeout=180,
    )
    agent_manager.register(ollama)

    context_builder = ContextBuilder(library_service, playlist_service)
    music_analyzer = MusicAnalyzer(agent_manager, context_builder)

    def music_source_factory():
        from spotify.auth import authenticate
        from spotify.adapter import SpotifyAdapter
        from spotify.client import SpotifyClient

        token_data = authenticate()
        client = SpotifyClient(token_data["access_token"])
        return SpotifyAdapter(client)

    app, window = create_app(
        database,
        track_repository,
        playlist_repository,
        library_service,
        playlist_service,
        orchestrator,
        agent_manager,
        context_builder,
        music_analyzer,
        music_source_factory,
    )
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
