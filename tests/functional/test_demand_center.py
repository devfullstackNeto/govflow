from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.web import main


def _issue(issue_id: int = 9) -> SimpleNamespace:
    return SimpleNamespace(
        id=issue_id,
        subject="Demanda real",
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


class Reader:
    def __init__(self) -> None:
        self.kwargs: dict[str, object] = {}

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

    def issues_page(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(issues=[_issue()], total_count=76)

    def issue(self, issue_id):
        if issue_id == 404:
            request = httpx.Request("GET", "https://redmine.example/issues/404.json")
            raise httpx.HTTPStatusError("not found", request=request, response=httpx.Response(404))
        return _issue(issue_id)


def test_demand_center_lists_first_page_without_filters(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands")

    assert response.status_code == 200
    assert reader.kwargs["offset"] == 0
    assert reader.kwargs["project_id"] is None
    assert reader.kwargs["status_id"] is None


@pytest.mark.parametrize(
    ("query", "project_id", "status_id"),
    [
        ("project_id=3", 3, None),
        ("status_id=2", None, 2),
        ("project_id=3&status_id=2", 3, 2),
    ],
)
def test_demand_center_accepts_independent_project_and_status_filters(
    monkeypatch,
    query: str,
    project_id: int | None,
    status_id: int | None,
) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get(f"/demands?{query}")

    assert response.status_code == 200
    assert reader.kwargs["project_id"] == project_id
    assert reader.kwargs["status_id"] == status_id


@pytest.mark.parametrize("query", ["tracker_id=", "priority_id=", "assigned_to_id="])
def test_demand_center_treats_empty_optional_ids_as_no_filter(
    monkeypatch,
    query: str,
) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get(f"/demands?{query}")

    assert response.status_code == 200
    assert reader.kwargs["tracker_id"] is None
    assert reader.kwargs["priority_id"] is None
    assert reader.kwargs["assigned_to_id"] is None


def test_demand_center_lists_real_fields_and_combined_filters(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get(
        "/demands?project_id=1&status_id=3&tracker_id=4&priority_id=2&assigned_to_id=5&page=2"
    )

    assert response.status_code == 200
    assert "Central de Demandas" in response.text
    assert "Demanda real" in response.text
    assert "Carlos" in response.text
    assert "http://redmine/issues/9" in response.text
    assert "page=3" in response.text
    assert reader.kwargs["project_id"] == 1
    assert reader.kwargs["status_id"] == 3
    assert reader.kwargs["tracker_id"] == 4
    assert reader.kwargs["priority_id"] == 2
    assert reader.kwargs["assigned_to_id"] == 5


def test_demand_center_preserves_status_filter_and_pagination(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands?status=open")

    assert response.status_code == 200
    assert reader.kwargs["status_id"] == "open"
    assert "status=open&amp;page=2" in response.text
    assert "Limpar filtros" in response.text


def test_demand_detail_displays_journals_and_redmine_link(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.journals = [
        {
            "created_on": "2026-08-11",
            "user": {"name": "Ana"},
            "notes": "Comentário",
            "details": [],
        }
    ]
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands/9")

    assert response.status_code == 200
    assert "Histórico" in response.text
    assert "Fluxo institucional" in response.text
    assert "Comentário" in response.text
    assert "http://redmine/issues/9" in response.text
    assert response.text.count("data-stage-open=") == 12
    assert 'id="homologation"' in response.text
    assert 'id="fiscal"' in response.text
    assert "/static/js/demand_actions.js" in response.text


def test_demand_detail_exposes_only_actions_allowed_for_current_role(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert 'data-action-open="triage"' in response.text
    assert 'data-action-open="start_execution"' not in response.text


def test_demand_detail_shows_journal_limitation_when_not_returned(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))

    response = TestClient(main.app).get("/demands/9")

    assert response.status_code == 200
    assert "O Redmine não retornou eventos de histórico" in response.text


def test_demand_detail_handles_not_found_and_redmine_unavailable(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    not_found = TestClient(main.app).get("/demands/404")

    class UnavailableReader(Reader):
        def demand_options(self):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(main, "_services", lambda: (UnavailableReader(), None, "http://redmine"))
    unavailable = TestClient(main.app).get("/demands")

    assert not_found.status_code == 404
    assert "Demanda não encontrada" in not_found.text
    assert unavailable.status_code == 200
    assert "Dados indisponíveis" in unavailable.text


def test_workflow_demo_lists_live_demands_without_writing(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))

    response = TestClient(main.app).get("/demo/workflow")

    assert response.status_code == 200
    assert "Demonstração ponta a ponta" in response.text
    assert 'href="/demands/9"' in response.text
