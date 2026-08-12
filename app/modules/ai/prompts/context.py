"""Contexto institucional independente de LLM."""

from dataclasses import dataclass

from app.web.dto.demand_wizard import DemandSummary


@dataclass(frozen=True)
class PromptContext:
    summary: DemandSummary
    language: str = "pt-BR"
    tone: str = "institucional"
    profile: str = "analista de requisitos"

    def variables(self) -> dict[str, str]:
        need = self.summary.need
        origin = self.summary.origin
        classification = self.summary.classification
        return {
            "titulo": need.titulo,
            "descricao": need.descricao,
            "objetivo": need.objetivo,
            "beneficio": need.beneficio_esperado or "Não informado",
            "area": origin.area,
            "sistema": origin.sistema,
            "solicitante": origin.solicitante,
            "urgencia": classification.urgencia,
            "idioma": self.language,
            "tom": self.tone,
            "perfil": self.profile,
        }
