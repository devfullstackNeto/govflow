from app.web.dto.demand_wizard import (
    AcceptanceCriteriaSuggestion,
    AiSuggestion,
    DemandClassification,
    DemandNeed,
    DemandOrigin,
    RequirementSuggestion,
    TaskSuggestion,
)
from app.web.services.demand_wizard_service import DemandWizardService


def test_service_builds_structured_summary_and_existing_demand_input() -> None:
    origin = DemandOrigin(area="TIC", sistema="Portal", solicitante="Ana", project_id=1)
    need = DemandNeed(titulo="Demanda", descricao="Descrição", objetivo="Objetivo")
    classification = DemandClassification(priority_id=2, urgencia="Alta")

    summary = DemandWizardService().build_summary(origin, need, classification)
    demand = DemandWizardService().to_create_demand_input(summary)

    assert "## Origem" in summary.summary_text
    assert demand.project_id == 1
    assert demand.priority_id == 2


def test_ai_preparation_dtos_are_empty_structures() -> None:
    assert AiSuggestion().model_dump() == {}
    assert RequirementSuggestion().model_dump() == {}
    assert AcceptanceCriteriaSuggestion().model_dump() == {}
    assert TaskSuggestion().model_dump() == {}
