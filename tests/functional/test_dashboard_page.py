from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main


class Reader:
    def overview(self):
        return SimpleNamespace(projects=1, users=1, trackers=1, statuses=1)

    def demand_options(self):
        return [SimpleNamespace(name="PDS", identifier="pds", description="Projeto")], [], []

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def issues_page(self, **kwargs):
        return SimpleNamespace(issues=[], total_count=0)


@pytest.mark.usefixtures("demo_portal")
def test_dashboard_renders_charts_links_and_empty_states(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))
    response = TestClient(main.app).get("/")

    assert response.status_code == 200
    assert 'id="chart-status"' not in response.text
    assert 'id="chart-project"' not in response.text
    assert 'id="chart-priority"' not in response.text
    assert "http://redmine/projects/pds" in response.text
    assert "Sem dados" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_dashboard_returns_http_200_when_redmine_fails(monkeypatch) -> None:
    class FailingReader:
        def demand_options(self):
            import httpx

            request = httpx.Request("GET", "http://redmine/issues.json")
            raise httpx.ConnectError("offline", request=request)

    monkeypatch.setattr(main, "_services", lambda: (FailingReader(), None, "http://redmine"))
    response = TestClient(main.app).get("/")

    assert response.status_code == 200
    assert "Redmine indisponível" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_dashboard_renders_issue_link(monkeypatch) -> None:
    class ReaderWithIssue(Reader):
        def issues_page(self, **kwargs):
            issues = [
                SimpleNamespace(
                    id=7,
                    subject="Demanda",
                    status={"id": 1, "name": "Nova"},
                    project={"name": "PDS"},
                    priority={"name": "Normal"},
                    assigned_to=None,
                )
            ]
            if kwargs["limit"] == 1:
                return SimpleNamespace(issues=[], total_count=1)
            return SimpleNamespace(issues=issues, total_count=1)

    monkeypatch.setattr(main, "_services", lambda: (ReaderWithIssue(), None, "http://redmine"))
    response = TestClient(main.app).get("/")

    assert "http://redmine/issues/7" in response.text
    assert 'href="/demands/7"' in response.text
    assert "Visão Executiva" in response.text
    assert "Ações rápidas" in response.text
    assert "Saúde do Ambiente" in response.text
    assert "chart-open-closed" in response.text
    assert "/demands?status=open" in response.text
    assert "/demands?status=closed" in response.text
