from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.modules.redmine.application.models import Issue, IssuePage
from app.web import main


class Reader:
    _projects = [
        SimpleNamespace(id=1, name="SGLA", identifier="sgla", description="Licenciamento"),
        SimpleNamespace(id=2, name="SISFLORA", identifier="sisflora", description="Flora"),
        SimpleNamespace(id=3, name="Portal SEMA", identifier="portal-sema", description="Portal"),
    ]

    def projects(self):
        return self._projects

    def trackers(self):
        return [SimpleNamespace(id=1, name="Demanda")]

    def project_details(self, _project_id):
        return SimpleNamespace(enabled_modules=[])

    def project_memberships(self, _project_id):
        return []

    def project_versions(self, _project_id):
        return []

    def project_categories(self, _project_id):
        return []

    def issues_page(self, **kwargs):
        limit = kwargs["limit"]
        offset = kwargs["offset"]
        project_id = kwargs["project_id"]
        issues = [
            Issue.model_validate(
                {
                    "id": project_id * 10,
                    "subject": f"Demanda do projeto {project_id}",
                    "project": {"id": project_id, "name": "Projeto"},
                    "tracker": {"id": 1, "name": "Demanda"},
                    "status": {"id": 1, "name": "Em Execução"},
                    "priority": {"id": 1, "name": "Normal"},
                    "updated_on": "2026-08-15T10:00:00Z",
                }
            )
        ]
        if limit == 1:
            issues = []
        return IssuePage(issues=issues, total_count=1, limit=limit, offset=offset)


@pytest.mark.usefixtures("demo_portal")
def test_projects_page_renders_complete_redmine_catalog(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))

    response = TestClient(main.app).get("/projects")

    assert response.status_code == 200
    for project in ("SGLA", "SISFLORA", "Portal SEMA"):
        assert project in response.text
    assert 'href="/projects/sgla"' in response.text
    assert 'href="/projects/sisflora"' in response.text
    assert response.text.count("Abrir Projeto 360") == 3


@pytest.mark.usefixtures("demo_portal")
def test_explicit_search_filters_catalog_and_project_360_is_real(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))
    client = TestClient(main.app)

    filtered = client.get("/projects?q=sisflora")
    detail = client.get("/projects/sisflora")

    assert "SISFLORA" in filtered.text
    assert "Portal SEMA" not in filtered.text
    assert detail.status_code == 200
    assert "Projeto 360 · Redmine real" in detail.text
    assert "Demanda do projeto 2" in detail.text
    assert "http://redmine/projects/sisflora" in detail.text


@pytest.mark.usefixtures("demo_portal")
def test_unknown_project_returns_friendly_404(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))

    response = TestClient(main.app).get("/projects/inexistente")

    assert response.status_code == 404
    assert "Página não encontrada" in response.text
