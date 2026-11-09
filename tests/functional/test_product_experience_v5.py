import pytest
from fastapi.testclient import TestClient

from app.web.main import app

client = TestClient(app)


@pytest.mark.usefixtures("demo_portal")
def test_my_work_has_role_based_operational_queues():
    response = client.get("/my-work?role=Validador")
    assert response.status_code == 200
    assert "Meu Trabalho" in response.text
    assert "Precisa da minha ação" in response.text
    assert "Itens atribuídos" in response.text
    assert "Aguardando atuação" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_global_search_finds_every_supported_kind():
    checks = {
        "DEM-SGLA": "Demanda",
        "SEMA": "Projeto",
        "SGLA": "Sistema",
        "REQ-SGLA": "Requisito",
        "Fernanda": "Pessoa",
        "TASK-SGLA": "Tarefa",
    }
    for query, kind in checks.items():
        response = client.get("/api/search", params={"q": query})
        assert response.status_code == 200
        assert kind in {item["kind"] for item in response.json()["results"]}


@pytest.mark.usefixtures("demo_portal")
def test_activity_center_uses_available_governance_data():
    response = client.get("/activities")
    assert response.status_code == 200
    assert "Notificações internas" in response.text
    assert "Atividade recente" in response.text
    assert "DEM-SGLA" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_global_shell_exposes_command_palette_onboarding_and_favorites():
    response = client.get("/")
    assert "Ctrl K" in response.text
    assert "Primeiros passos" in response.text
    assert "Refazer tour" in response.text
    assert "Favoritar página" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_center_supports_saved_filters():
    response = client.get("/demands")
    assert "Salvar filtro" in response.text
    assert "Usar filtro salvo" in response.text
