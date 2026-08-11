"""Serviço puro de consolidação do wizard, sem dependências externas."""

from app.modules.redmine.application.demand_service import DemandInput
from app.web.dto.demand_wizard import DemandClassification, DemandNeed, DemandOrigin, DemandSummary


class DemandWizardService:
    """Gera o fallback legível e adapta o resumo ao caso de uso existente."""

    def build_summary(
        self,
        origin: DemandOrigin,
        need: DemandNeed,
        classification: DemandClassification,
        custom_field_names: set[str] | None = None,
    ) -> DemandSummary:
        benefit = need.beneficio_esperado or "Não informado"
        due_date = (
            classification.due_date.isoformat()
            if classification.due_date
            else "Não informada"
        )
        custom_field_names = custom_field_names or set()
        values = {
            "Área Solicitante": origin.area,
            "Solicitante": origin.solicitante,
            "Sistema": origin.sistema,
            "Objetivo": need.objetivo,
            "Benefício Esperado": benefit,
            "Urgência Declarada": classification.urgencia,
        }
        complementary = [
            f"{name}: {value}"
            for name, value in values.items()
            if name not in custom_field_names and value != "Não informado"
        ]
        context = "\n".join(complementary) or "Registrado nos campos personalizados."
        text = (
            "## Origem\n\n"
            "## Necessidade\n\n"
            f"{need.descricao}\n\n"
            "## Contexto complementar\n\n"
            f"{context}\n\n"
            "## Classificação\n\n"
            f"Tracker: {classification.tracker_id or 'Não informado'}\n"
            f"Prioridade: {classification.priority_id or 'Não informada'}\n"
            f"Responsável: {classification.assigned_to_id or 'Não informado'}\n"
            f"Data prevista: {due_date}"
        )
        return DemandSummary(
            origin=origin,
            need=need,
            classification=classification,
            summary_text=text,
        )

    def to_create_demand_input(
        self,
        summary: DemandSummary,
        custom_fields: list[dict[str, object]] | None = None,
    ) -> DemandInput:
        return DemandInput(
            project_id=summary.origin.project_id,
            requester_area=summary.origin.area,
            title=summary.need.titulo,
            description=summary.summary_text,
            priority_id=summary.classification.priority_id,
            requester=summary.origin.solicitante,
            tracker_id=summary.classification.tracker_id,
            assigned_to_id=summary.classification.assigned_to_id,
            due_date=(
                summary.classification.due_date.isoformat()
                if summary.classification.due_date
                else None
            ),
            custom_fields=custom_fields or None,
        )
