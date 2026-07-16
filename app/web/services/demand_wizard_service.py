"""Serviço puro de consolidação do futuro wizard, sem dependências externas."""

from app.modules.redmine.application.demand_service import DemandInput
from app.web.dto.demand_wizard import DemandClassification, DemandNeed, DemandOrigin, DemandSummary


class DemandWizardService:
    """Valida etapas, gera resumo estruturado e adapta para o caso de uso existente."""

    def build_summary(
        self,
        origin: DemandOrigin,
        need: DemandNeed,
        classification: DemandClassification,
    ) -> DemandSummary:
        benefit = need.beneficio_esperado or "Não informado"
        due_date = (
            classification.due_date.isoformat() if classification.due_date else "Não informada"
        )
        text = (
            "## Origem\n\n"
            f"Área: {origin.area}\nSistema: {origin.sistema}\nSolicitante: {origin.solicitante}\n\n"
            "## Necessidade\n\n"
            f"Título: {need.titulo}\n\nDescrição: {need.descricao}\n\nObjetivo: {need.objetivo}\n\n"
            f"Benefício Esperado: {benefit}\n\n## Classificação\n\n"
            f"Prioridade: {classification.priority_id or 'Não informada'}\n"
            f"Urgência: {classification.urgencia}\n"
            f"Responsável: {classification.assigned_to_id or 'Não informado'}\n"
            f"Tracker: {classification.tracker_id or 'Não informado'}\n"
            f"Data Prevista: {due_date}"
        )
        return DemandSummary(
            origin=origin,
            need=need,
            classification=classification,
            summary_text=text,
        )

    def to_create_demand_input(self, summary: DemandSummary) -> DemandInput:
        """Mantém compatibilidade com o CreateDemandUseCase sem modificá-lo."""

        return DemandInput(
            project_id=summary.origin.project_id,
            requester_area=summary.origin.area,
            title=summary.need.titulo,
            description=summary.summary_text,
            priority_id=summary.classification.priority_id,
            requester=summary.origin.solicitante,
        )
