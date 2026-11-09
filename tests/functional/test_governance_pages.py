from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main

app = main.app


@pytest.mark.usefixtures("demo_portal")
def test_governance_dashboard_and_gate_filters() -> None:
    client = TestClient(app)
    dashboard = client.get("/governance")
    blocked = client.get("/governance/gates?state=Bloqueado")

    assert dashboard.status_code == 200
    assert "Painel de Governança" in dashboard.text
    assert "Requisitos e requisitos não funcionais com tarefa" in dashboard.text
    assert blocked.status_code == 200
    assert "Bloqueado" in blocked.text
    assert ">Liberado<" not in blocked.text


@pytest.mark.usefixtures("demo_portal")
def test_inconsistency_filter_and_traceability_matrix() -> None:
    client = TestClient(app)
    inconsistencies = client.get("/governance/inconsistencies?severity=M%C3%A9dia")
    traceability = client.get("/governance/traceability/DEM-SGLA-001")

    assert inconsistencies.status_code == 200
    assert "Requisito sem tarefa" in inconsistencies.text
    assert traceability.status_code == 200
    assert "Cobertura" in traceability.text
    assert "80%" in traceability.text
    assert "REQ-SGLA-001" in traceability.text


@pytest.mark.usefixtures("demo_portal")
def test_traceability_without_requirements_uses_not_calculated_empty_state() -> None:
    response = TestClient(app).get("/governance/traceability/DEM-SGLA-002")

    assert response.status_code == 200
    assert "Não calculada" in response.text
    assert "Nenhum requisito foi vinculado ainda" in response.text
    assert "0% de 0" not in response.text
    assert "requisitos/RNFs" not in response.text


@pytest.mark.usefixtures("demo_portal")
def test_print_export_and_full_cycle_are_non_automatic() -> None:
    client = TestClient(app)
    report = client.get("/reports/demands/DEM-SGLA-001/print")
    full_cycle = client.get("/demo/sema/full-cycle")

    assert report.status_code == 200
    assert "Relatório de acompanhamento — GovFlow" in report.text
    assert "Não oficial" in report.text
    assert full_cycle.status_code == 200
    assert "Ciclo completo guiado" in full_cycle.text
    assert "nenhuma transição é executada" in full_cycle.text


@pytest.mark.usefixtures("demo_portal")
def test_unknown_traceability_demand_returns_404() -> None:
    response = TestClient(app).get("/governance/traceability/UNKNOWN")

    assert response.status_code == 404


@pytest.mark.usefixtures("demo_portal")
def test_governance_search_filters_preserve_values_in_url_form() -> None:
    response = TestClient(app).get(
        "/governance?q=DEM-SGLA-001&gate=Liberado&checklist=complete&requirement=REQ-SGLA"
    )

    assert response.status_code == 200
    assert 'value="DEM-SGLA-001"' in response.text
    assert 'value="REQ-SGLA"' in response.text
    assert 'href="/governance/traceability/DEM-SGLA-002"' not in response.text


def test_presentation_mode_hides_irrelevant_technical_navigation(monkeypatch) -> None:
    settings = SimpleNamespace(demo_mode=True, presentation_mode=True)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))

    response = TestClient(app).get("/projects/sema")

    assert "Modo apresentação" in response.text
    assert "Ambiente de Demonstração" in response.text
    assert "Administração" not in response.text
    assert "Sugestões Inteligentes" not in response.text
