from ai.contracts import GenerationRequest, GenerationResponse
from ai.exceptions import AIProviderNotFoundError
from ai.providers.base import AIProvider


class AgentManager:

    def __init__(self, default_provider: str | None = None):
        self._providers: dict[str, AIProvider] = {}
        self._default_provider = default_provider

    def register(self, provider: AIProvider) -> None:
        name = provider.name.strip()

        if not name:
            raise ValueError("El nombre del proveedor no puede estar vacío.")

        if name in self._providers:
            raise ValueError(f"Ya existe un proveedor registrado como '{name}'.")

        self._providers[name] = provider

        if self._default_provider is None:
            self._default_provider = name

    def replace(self, provider: AIProvider) -> None:
        name = provider.name.strip()

        if not name:
            raise ValueError("El nombre del proveedor no puede estar vacío.")

        self._providers[name] = provider
        self._default_provider = name

    def set_default(self, name: str) -> None:
        if name not in self._providers:
            raise AIProviderNotFoundError(
                f"No existe el proveedor de IA '{name}'."
            )

        self._default_provider = name

    def get_provider(self, name: str | None = None) -> AIProvider:
        provider_name = name or self._default_provider

        if provider_name is None:
            raise AIProviderNotFoundError("No hay proveedores de IA registrados.")

        if provider_name not in self._providers:
            raise AIProviderNotFoundError(
                f"No existe el proveedor de IA '{provider_name}'."
            )

        return self._providers[provider_name]

    def generate(
        self,
        request: GenerationRequest,
        provider_name: str | None = None
    ) -> GenerationResponse:
        provider = self.get_provider(provider_name)
        return provider.generate(request)
