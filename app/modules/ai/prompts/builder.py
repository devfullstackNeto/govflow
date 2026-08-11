"""Constrói prompts estruturados sem conhecer providers."""

from dataclasses import dataclass

from app.modules.ai.domain.models import AiRequest, PromptMetadata
from app.modules.ai.prompts.context import PromptContext
from app.modules.ai.prompts.render import PromptRender
from app.modules.ai.prompts.templates import PromptTemplate
from app.web.dto.demand_wizard import DemandSummary


@dataclass(frozen=True)
class PromptResult:
    system_prompt: str
    user_prompt: str
    tokens_estimados: int
    template: PromptTemplate
    variaveis_utilizadas: dict[str, str]


class PromptBuilder:
    def build_result(self, context: PromptContext, template: PromptTemplate) -> PromptResult:
        values = context.variables()
        missing = set(template.variables) - values.keys()
        if missing:
            raise ValueError(f"Variáveis obrigatórias ausentes: {', '.join(sorted(missing))}")
        renderer = PromptRender()
        system = renderer.render(template.system_prompt, values)
        user = renderer.render(template.user_prompt, values)
        return PromptResult(system, user, max(1, (len(system) + len(user)) // 4), template, values)

    def build(self, template: str, summary: DemandSummary) -> AiRequest:
        """Compatibilidade com o provider falso da Sprint 11A."""
        return AiRequest(
            prompt=summary.summary_text,
            metadata=PromptMetadata(template=template),
            demand_summary=summary,
        )
