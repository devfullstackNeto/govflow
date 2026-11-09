from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main


class DemandReader:
    def demand_options(self):
        return (
            [SimpleNamespace(id=1, name="PDS")],
            [SimpleNamespace(id=2, name="Normal")],
            [SimpleNamespace(id=3, name="Nova")],
        )

    def trackers(self):
        return [SimpleNamespace(id=4, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=5, firstname="Ana", login="ana")]

    def issue(self, issue_id):
        return SimpleNamespace(
            id=issue_id,
            subject="Demanda de apresentação",
            project={"name": "PDS"},
            tracker={"id": 2, "name": "Demanda"},
            status={"id": 1, "name": "Nova"},
            priority={"name": "Normal"},
            assigned_to={"name": "Ana"},
            author={"name": "Carlos"},
            created_on="2026-08-11T10:00:00Z",
            updated_on="2026-08-11T11:00:00Z",
            description="Descrição",
            custom_fields=[{"id": 1, "name": "Área Solicitante", "value": "CSTI"}],
            journals=[],
            relations=[],
        )


def test_analyst_governance_has_compact_kpis_and_real_attention_items(monkeypatch) -> None:
    settings = SimpleNamespace(demo_mode=True, presentation_mode=False)
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: settings),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/governance")

    assert response.status_code == 200
    assert 'class="governance-kpis"' in response.text
    assert "Demandas monitoradas" in response.text
    assert "Demandas bloqueadas" in response.text
    assert "Inconsistências" in response.text
    assert "Com Engenharia" in response.text
    assert "Exigem atenção" in response.text
    assert 'href="/governance/gates?state=Bloqueado"' in response.text
    assert 'title="Governança" aria-current="page"' in response.text


@pytest.mark.usefixtures("demo_portal")
def test_operational_gates_open_read_only_details_with_demand_links() -> None:
    response = TestClient(main.app).get("/governance/gates?state=Bloqueado")

    assert response.status_code == 200
    assert "Gates e Pendências" in response.text
    assert 'data-dialog-open="gate-1"' in response.text
    assert "G5 — Pronta para homologação" in response.text
    assert "Requisitos avaliados" in response.text
    assert "Demandas relacionadas" in response.text
    assert 'href="/governance/traceability/DEM-SGLA-' in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_tabs_have_visible_default_and_persistence_hooks(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "_services",
        lambda: (DemandReader(), None, "http://redmine"),
    )
    client = TestClient(main.app)

    detail = client.get("/demands/9")
    script = client.get("/static/js/presentation_polish.js")

    assert detail.status_code == 200
    assert 'href="#summary" aria-current="page"' in detail.text
    assert 'href="#planning"' in detail.text
    assert 'href="#execution"' in detail.text
    assert 'href="#history"' in detail.text
    assert script.status_code == 200
    assert "govflow:detail-tab" in script.text
    assert "localStorage.setItem" in script.text
    assert "aria-current" in script.text


@pytest.mark.usefixtures("demo_portal")
def test_engineering_uses_institutional_labels_and_demo_disclosure() -> None:
    response = TestClient(main.app).get("/engineering")

    assert response.status_code == 200
    assert "ENTERPRISE ARCHITECT — MODO DEMONSTRAÇÃO" in response.text
    assert "Nenhum repositório Enterprise Architect real está conectado" in response.text
    assert "Demanda Redmine" in response.text
    assert "Pacote de Engenharia" in response.text
    assert "Requisitos / Casos de Uso / Regras / RNFs" in response.text
    for label in (
        "Requisito",
        "Caso de Uso",
        "Regra de Negócio",
        "Requisito Não Funcional",
    ):
        assert label in response.text
    assert "Requirement de demonstração" not in response.text
    assert "Use Case de demonstração" not in response.text
    assert "Business Rule de demonstração" not in response.text
    assert "Non-Functional Requirement de demonstração" not in response.text


def test_administrator_sees_complete_menu_and_read_only_configuration(monkeypatch) -> None:
    settings = SimpleNamespace(
        demo_mode=True,
        presentation_mode=False,
        engineering_provider="demo",
    )
    status = SimpleNamespace(
        running=True,
        docker="Disponível",
        container="redmine",
        rails="OK",
        bundle="OK",
    )
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: settings),
    )
    monkeypatch.setattr(main, "AdminDoctor", lambda: SimpleNamespace(run=lambda: status))
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Administrador")

    response = client.get("/admin/infrastructure")

    assert response.status_code == 200
    for item in (
        "Administração",
        "Integrações",
        "Workflow",
        "Gates",
        "Catálogos",
        "Diagnóstico",
    ):
        assert item in response.text
    assert "Workflow institucional — PDS 2.0" in response.text
    assert "Configuração dos Gates do PDS" in response.text
    assert "12 macroestados PDS" in response.text
    assert "7 estados auxiliares" in response.text
    assert response.text.count("<tr data-origin=") == 42
    for gate in range(1, 9):
        assert f">G{gate}<" in response.text
