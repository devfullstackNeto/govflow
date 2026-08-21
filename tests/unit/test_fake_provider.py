from app.modules.ai.prompts.builder import PromptBuilder
from app.modules.ai.providers import FakeProvider
from app.web.dto.demand_wizard import DemandClassification, DemandNeed, DemandOrigin, DemandSummary


def test_fake_provider_generates_deterministic_engineering_artifacts() -> None:
    summary = DemandSummary(
        origin=DemandOrigin(area="TI", sistema="Portal", solicitante="Ana", project_id=1),
        need=DemandNeed(
            titulo="Demanda",
            descricao="registrar solicitacao",
            objetivo="melhorar atendimento",
            beneficio_esperado="agilidade",
        ),
        classification=DemandClassification(),
        summary_text="Resumo",
    )
    provider = FakeProvider()
    builder = PromptBuilder()
    outputs = [
        provider.generate_user_story(builder.build("user_story", summary)).content,
        provider.generate_requirements(builder.build("requirements", summary)).content,
        provider.generate_acceptance(builder.build("acceptance", summary)).content,
        provider.generate_test_cases(builder.build("tests", summary)).content,
        provider.generate_tasks(builder.build("tasks", summary)).content,
        provider.generate_risks(builder.build("risks", summary)).content,
        provider.generate_summary(builder.build("summary", summary)).content,
    ]
    assert "Como Ana" in outputs[0]
    assert "RF01" in outputs[1] and "RNF01" in outputs[1]
    assert "CT01" in outputs[3] and "Implantação" in outputs[4]
    assert outputs == [
        provider.generate_user_story(builder.build("user_story", summary)).content,
        provider.generate_requirements(builder.build("requirements", summary)).content,
        provider.generate_acceptance(builder.build("acceptance", summary)).content,
        provider.generate_test_cases(builder.build("tests", summary)).content,
        provider.generate_tasks(builder.build("tasks", summary)).content,
        provider.generate_risks(builder.build("risks", summary)).content,
        provider.generate_summary(builder.build("summary", summary)).content,
    ]
