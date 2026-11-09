import pytest
from fastapi.testclient import TestClient

from app.web.main import app

client = TestClient(app)


@pytest.mark.usefixtures("demo_portal")
def test_new_demand_has_premium_journey_and_reactive_coach():
    response = client.get("/demands/new")
    assert response.status_code == 200
    for marker in (
        "journey-header",
        "wizard-workspace",
        "wizard-coach",
        "Qualidade do preenchimento atual",
        "Ver exemplo preenchido",
        "Ver orientações detalhadas",
        "Glossário rápido",
        "Salvar rascunho",
        "Revisar etapa",
    ):
        assert marker in response.text


@pytest.mark.usefixtures("demo_portal")
def test_problem_step_has_semantic_cards_counters_and_optional_context():
    response = client.get("/demands/new")
    for text in (
        "Descrição principal",
        "Impacto e contexto",
        "Título da demanda",
        "Problema atual",
        "Quem é afetado?",
        "Situação existente",
        "Frequência do problema",
        "Impacto percebido",
    ):
        assert text in response.text
    assert response.text.count("data-count-output") == 4


@pytest.mark.usefixtures("demo_portal")
def test_sema_project_has_executive_hero_metadata():
    response = client.get("/projects/sema")
    assert response.status_code == 200
    assert "project-hero" in response.text
    assert "Situação acompanhada" in response.text
    assert "Sprint atual" in response.text
    assert "Responsável" in response.text
    assert "Última atualização" in response.text
