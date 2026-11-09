from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main


class Reader:
    def demand_options(self):
        return (
            [SimpleNamespace(id=1, name="PDS")],
            [SimpleNamespace(id=2, name="Normal", is_default=True)],
            [],
        )

    def trackers(self):
        return [SimpleNamespace(id=3, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=4, firstname="Ana", login="ana")]

    def project_details(self, project_id):
        return SimpleNamespace(
            id=project_id,
            trackers=self.trackers(),
            issue_custom_fields=[],
        )


class Writer:
    def __init__(self) -> None:
        self.called = False

    def execute(self, _demand):
        self.called = True
        raise AssertionError("A escrita não deve ser chamada quando a validação falha.")


@pytest.mark.usefixtures("demo_portal")
def test_wizard_preserves_values_and_renders_accessible_errors(monkeypatch) -> None:
    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))
    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "999",
            "requester_area": "TI",
            "sistema": "Portal",
            "requester": "Ana",
            "title": "Demanda preservada",
            "description": "Descrição preservada",
            "objetivo": "Objetivo preservado",
            "beneficio_esperado": "Benefício preservado",
            "tracker_id": "3",
            "priority_id": "2",
            "assigned_to_id": "4",
            "urgencia": "Alta",
            "due_date": "2026-12-01",
        },
    )

    assert response.status_code == 200
    assert writer.called is False
    assert "Revise os campos destacados antes de continuar." in response.text
    assert 'role="alert"' in response.text
    assert 'aria-live="assertive"' in response.text
    assert 'value="TI"' in response.text
    assert "Descrição preservada</textarea>" in response.text
    assert "Objetivo preservado</textarea>" in response.text
    assert "Benefício preservado</textarea>" in response.text
    assert 'id="tracker-id" name="tracker_id" type="hidden" value="3"' in response.text
    assert 'value="2" selected' in response.text
    assert 'value="4" selected' in response.text
    assert "<option selected>Alta</option>" in response.text
    assert 'value="2026-12-01"' in response.text
    assert 'aria-invalid="true"' in response.text
    assert 'aria-describedby="project_id-error"' in response.text
    assert 'id="project_id-error"' in response.text
    assert "api_key" not in response.text.lower()
    assert 'data-server-error-step="1"' in response.text


@pytest.mark.usefixtures("demo_portal")
def test_wizard_preserves_draft_ids_and_frequency_after_server_error(monkeypatch) -> None:
    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))

    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "sistema": "Portal",
            "requester": "Ana",
            "title": "teste",
            "description": "Descrição específica preservada após uma falha de validação.",
            "objetivo": "Reduzir o tempo de atendimento da equipe solicitante.",
            "tracker_id": "3",
            "priority_id": "2",
            "assigned_to_id": "4",
            "problem_frequency": "Diária",
            "draft_id": "draft-controlado-1",
        },
    )

    assert response.status_code == 200
    assert writer.called is False
    assert 'name="draft_id" value="draft-controlado-1"' in response.text
    assert 'value="1" selected' in response.text
    assert 'value="2" selected' in response.text
    assert 'value="4" selected' in response.text
    assert "<option selected>Diária</option>" in response.text
