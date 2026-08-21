from types import SimpleNamespace

import httpx

from app.modules.redmine.application.models import Issue, IssuePage
from app.web.services.project_center_service import ProjectCenterService


def _issue(issue_id: int, status: str, updated_on: str) -> Issue:
    return Issue.model_validate(
        {
            "id": issue_id,
            "subject": f"Demanda {issue_id}",
            "project": {"id": 1, "name": "SGLA"},
            "status": {"id": issue_id, "name": status},
            "updated_on": updated_on,
        }
    )


class Reader:
    def __init__(self) -> None:
        self.projects = [
            SimpleNamespace(id=1, name="SGLA", identifier="sgla", description="Licenciamento"),
            SimpleNamespace(id=2, name="SISFLORA", identifier="sisflora", description="Flora"),
        ]
        self.pages = {
            1: [
                _issue(1, "Em Execução", "2026-08-15T10:00:00Z"),
                _issue(2, "Bloqueada", "2026-08-15T11:00:00Z"),
                _issue(3, "Encerrada", "2026-08-14T11:00:00Z"),
            ],
            2: [_issue(4, "Em Homologação", "2026-08-15T09:00:00Z")],
        }

    def demand_options(self):
        statuses = [
            SimpleNamespace(name="Nova", is_closed=False),
            SimpleNamespace(name="Encerrada", is_closed=True),
        ]
        return self.projects, [], statuses

    def issues_page(self, *, limit, offset, project_id, status_id):
        assert status_id == "*"
        issues = self.pages[project_id][offset : offset + limit]
        return IssuePage(
            issues=issues,
            total_count=len(self.pages[project_id]),
            limit=limit,
            offset=offset,
        )


def test_catalog_keeps_all_visible_projects_and_aggregates_real_issues() -> None:
    center = ProjectCenterService().catalog(Reader(), "http://redmine")

    assert [project.identifier for project in center.projects] == ["sgla", "sisflora"]
    assert center.projects[0].total_demands == 3
    assert center.projects[0].open_demands == 2
    assert center.projects[0].in_execution == 1
    assert center.projects[0].blocked == 1
    assert center.projects[1].in_homologation == 1
    assert center.projects[1].redmine_url == "http://redmine/projects/sisflora"


def test_detail_selects_one_project_without_changing_catalog_contract() -> None:
    reader = Reader()

    detail = ProjectCenterService().detail(reader, "sisflora", "http://redmine")

    assert detail is not None
    assert detail.project.name == "SISFLORA"
    assert [issue.id for issue in detail.issues] == [4]
    assert [project.name for project in reader.projects] == ["SGLA", "SISFLORA"]


def test_catalog_returns_friendly_state_when_redmine_is_unavailable() -> None:
    class UnavailableReader:
        def demand_options(self):
            request = httpx.Request("GET", "http://redmine/projects.json")
            raise httpx.ConnectError("offline", request=request)

    center = ProjectCenterService().catalog(UnavailableReader(), "http://redmine")

    assert not center.available
    assert center.projects == ()
    assert "não foi possível" in center.error_message.lower()
