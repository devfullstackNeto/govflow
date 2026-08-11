"""Orquestra prompts e providers sem conhecer FastAPI ou transporte."""

from app.modules.ai.domain.models import AiGenerationResult, AiSuggestion
from app.modules.ai.prompts.builder import PromptBuilder
from app.modules.ai.providers.base import AiProvider
from app.modules.ai.providers.registry import ProviderRegistry
from app.web.dto.demand_wizard import DemandSummary


class AiService:
    def __init__(
        self,
        provider: AiProvider | ProviderRegistry,
        builder: PromptBuilder | None = None,
    ) -> None:
        self._source = provider
        self._builder = builder or PromptBuilder()

    def _provider(self, name: str = "fake") -> AiProvider:
        if isinstance(self._source, ProviderRegistry):
            return self._source.get(name)
        return self._source

    def generate(
        self,
        summary: DemandSummary,
        provider_name: str = "fake",
    ) -> AiGenerationResult:
        provider = self._provider(provider_name)
        methods = {
            "user_story": provider.generate_user_story,
            "requirements": provider.generate_requirements,
            "acceptance": provider.generate_acceptance,
            "tasks": provider.generate_tasks,
            "tests": provider.generate_test_cases,
            "risks": provider.generate_risks,
            "summary": provider.generate_summary,
        }
        responses = {
            name: method(self._builder.build(name, summary))
            for name, method in methods.items()
        }
        return AiGenerationResult(
            suggestions=[
                AiSuggestion(kind=name, content=response.content)
                for name, response in responses.items()
            ],
            user_story=responses["user_story"].content,
            requirements=responses["requirements"].content,
            acceptance=responses["acceptance"].content,
            tasks=responses["tasks"].content,
            tests=responses["tests"].content,
            risks=responses["risks"].content,
            summary=responses["summary"].content,
        )
