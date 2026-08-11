"""Registro de providers de IA disponíveis localmente."""

from app.modules.ai.providers.base import AiProvider


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, AiProvider] = {}

    def register(self, name: str, provider: AiProvider) -> None:
        self._providers[name] = provider

    def get(self, name: str = "fake") -> AiProvider:
        return self._providers[name]

    def list(self) -> list[str]:
        return list(self._providers)
