from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main


class Reader:
    def demand_options(self):
        return (
            [SimpleNamespace(id=1, name="SEMA")],
            [SimpleNamespace(id=2, name="Normal", is_default=True)],
            [],
        )

    def trackers(self):
        return [SimpleNamespace(id=3, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=4, firstname="Ana", lastname="Souza", login="ana")]


@pytest.mark.usefixtures("demo_portal")
def test_wizard_v4_uses_searchable_catalogs_hints_and_quality_panel(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), object(), "http://redmine"))

    response = TestClient(main.app).get("/demands/new")

    assert response.status_code == 200
    assert response.text.count("data-stepper-item") == 6
    assert 'list="area-catalog"' in response.text
    assert 'list="system-catalog"' in response.text
    assert "Superintendência de Licenciamento" in response.text
    assert "SGLA" in response.text
    assert "/static/js/demand_wizard.js?v=tracker-confirmation-20260901" in response.text
    assert "Evite" in response.text
    assert 'id="quality-alerts"' in response.text
    assert "Criar Demanda no Redmine" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_project_360_tabs_and_context_are_preserved_in_url() -> None:
    client = TestClient(main.app)
    overview = client.get("/projects/sema")
    engineering = client.get("/projects/sema?tab=engineering")
    team = client.get("/projects/sema?tab=team")

    assert overview.status_code == 200
    assert overview.text.count("cockpit-tabs") == 1
    assert "Próximas ações" in overview.text
    assert 'href="?tab=engineering"' in overview.text
    assert "REQ" not in overview.text
    assert "Provider EA de demonstração" in engineering.text
    assert "Ana Souza" in team.text
    assert "Demandante" in team.text


@pytest.mark.usefixtures("demo_portal")
def test_unknown_real_project_does_not_fall_back_to_demo_cockpit(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (None, None, None))
    response = TestClient(main.app).get("/projects/inexistente")

    assert response.status_code == 404
    assert "Projeto 360º · ambiente demonstrativo" not in response.text


def test_wizard_script_contains_progressive_validation_and_redmine_catalogs() -> None:
    script = (main.BASE_DIR / "static" / "js" / "demand_wizard.js").read_text(encoding="utf-8")

    assert "qualityAlerts" in script
    assert "Contexto insuficiente" in script
    assert "options.categories" in script
    assert "options.versions" in script
    assert "Urgência elevada" in script
    assert "const related = selectedArea" in script
    assert "const remaining = selectedArea" in script
    assert "const visible = [...related, ...remaining]" in script
