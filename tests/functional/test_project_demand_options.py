from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.web import main


class Reader:
    def demand_options(self):
        return (
            [SimpleNamespace(id=1, name="PDS", identifier="pds")],
            [SimpleNamespace(id=2, name="Normal", is_default=True)],
            [],
        )

    def trackers(self):
        return [
            SimpleNamespace(id=3, name="Demanda"),
            SimpleNamespace(id=9, name="Defeito"),
        ]

    def users(self):
        return [SimpleNamespace(id=4, firstname="Ana", login="ana")]

    def project_details(self, _project_id):
        return SimpleNamespace(
            trackers=[SimpleNamespace(id=3, name="Demanda")],
            issue_custom_fields=[],
        )

    def project_memberships(self, _project_id):
        return [SimpleNamespace(user=SimpleNamespace(id=4, name="Ana"), group=None)]

    def custom_fields(self):
        return []


@pytest.mark.usefixtures("demo_portal")
def test_project_options_endpoint_returns_confirmed_options(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), object(), "http://redmine"))

    response = TestClient(main.app).get("/api/projects/1/demand-options")

    assert response.status_code == 200
    assert response.json()["project_id"] == 1
    assert response.json()["trackers"] == [{"id": 3, "name": "Demanda", "default_status": None}]
    assert response.json()["assignees"] == [{"id": 4, "name": "Ana"}]
    assert response.json()["compatibility"]["trackers_confirmed"] is True


@pytest.mark.usefixtures("demo_portal")
def test_project_options_endpoint_rejects_unknown_project(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), object(), "http://redmine"))

    response = TestClient(main.app).get("/api/projects/999/demand-options")

    assert response.status_code == 404
    assert response.json()["detail"] == "Projeto não encontrado."


@pytest.mark.usefixtures("demo_portal")
def test_project_options_endpoint_handles_redmine_unavailability(monkeypatch) -> None:
    class UnavailableReader(Reader):
        def demand_options(self):
            raise httpx.ConnectError("unavailable")

    monkeypatch.setattr(
        main, "_services", lambda: (UnavailableReader(), object(), "http://redmine")
    )

    response = TestClient(main.app).get("/api/projects/1/demand-options")

    assert response.status_code == 503
    assert response.json()["detail"] == "Não foi possível carregar as opções do projeto."


@pytest.mark.usefixtures("demo_portal")
def test_post_rejects_tracker_incompatible_with_project(monkeypatch) -> None:
    class Writer:
        called = False

        def execute(self, _demand):
            self.called = True

    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))

    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "sistema": "Portal",
            "requester": "Ana",
            "title": "Demanda incompatível",
            "description": "Descrição válida",
            "objetivo": "Melhorar",
            "tracker_id": "9",
            "priority_id": "2",
            "assigned_to_id": "4",
        },
    )

    assert response.status_code == 200
    assert writer.called is False
    assert "Selecione o tipo de registro Demanda" in response.text
    assert 'id="tracker-id" name="tracker_id" type="hidden" value="3"' in response.text


@pytest.mark.usefixtures("demo_portal")
def test_post_rejects_assignee_incompatible_with_project(monkeypatch) -> None:
    class Writer:
        called = False

        def execute(self, _demand):
            self.called = True

    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))

    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "sistema": "Portal",
            "requester": "Ana",
            "title": "Responsável incompatível",
            "description": "Descrição válida",
            "objetivo": "Melhorar",
            "tracker_id": "3",
            "priority_id": "2",
            "assigned_to_id": "99",
        },
    )

    assert response.status_code == 200
    assert writer.called is False
    assert "Responsável inválido." in response.text
