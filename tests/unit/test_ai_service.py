from app.modules.ai.application.service import AiService
from app.modules.ai.prompts.builder import PromptBuilder
from app.modules.ai.providers import FakeProvider
from app.web.dto.demand_wizard import DemandClassification, DemandNeed, DemandOrigin, DemandSummary


def _summary() -> DemandSummary:
    return DemandSummary(
        origin=DemandOrigin(area="TI", sistema="Portal", solicitante="Ana", project_id=1),
        need=DemandNeed(titulo="Demanda", descricao="Descricao", objetivo="Objetivo"),
        classification=DemandClassification(),
        summary_text="Resumo da demanda",
    )


def test_prompt_builder_and_fake_provider_are_local() -> None:
    request = PromptBuilder().build("user_story", _summary())
    story = FakeProvider().generate_user_story(request).content
    assert request.metadata.template == "user_story"
    assert story.startswith("Como Ana")
    assert "Quero Descricao" in story
    assert "Para Objetivo" in story


def test_ai_service_generates_typed_suggestions() -> None:
    result = AiService(FakeProvider()).generate(_summary())
    assert len(result.suggestions) == 7
    assert {item.kind for item in result.suggestions} == {
        "user_story",
        "requirements",
        "acceptance",
        "tests",
        "tasks",
        "risks",
        "summary",
    }
    assert result.summary is not None
