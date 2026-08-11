from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.modules.redmine.application.models import CreatedIssue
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

    def custom_fields(self):
        return []


class Writer:
    def execute(self, _demand):
        return CreatedIssue(id=77, subject="Demanda")


def test_success_page_shows_summary_and_navigation(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), Writer(), "http://redmine"))
    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "1", "requester_area": "TI", "sistema": "Portal",
            "requester": "Ana", "title": "Demanda", "description": "Descrição válida",
            "objetivo": "Melhorar", "tracker_id": "3", "priority_id": "2",
            "assigned_to_id": "4", "urgencia": "Normal", "due_date": "2026-12-01",
        },
    )

    assert response.status_code == 200
    assert "Issue #77" in response.text
    assert "http://redmine/issues/77" in response.text
    assert "Registrar nova demanda" in response.text
    assert "## Necessidade" in response.text


def test_writer_failure_returns_sanitized_error_page(monkeypatch) -> None:
    class FailedWriter:
        def execute(self, _demand):
            raise RuntimeError("secret-api-key")

    monkeypatch.setattr(main, "_services", lambda: (Reader(), FailedWriter(), "http://redmine"))
    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "title": "Demanda",
            "description": "Descrição",
            "requester": "Ana",
        },
    )

    assert response.status_code == 502
    assert "Não foi possível criar a demanda" in response.text
    assert "secret-api-key" not in response.text
