from types import SimpleNamespace

import httpx

from app.modules.redmine.application.models import Issue, IssuePage
from app.web.services.project_center_service import (
    PROJECT_PAGE_SIZE,
    ProjectCenterService,
)


def _issue(issue_id: int, updated_on: str) -> Issue:
    return Issue.model_validate(
        {
            "id": issue_id,
            "subject": f"Demanda {issue_id}",
            "project": {"id": 2, "name": "SISFLORA"},
            "tracker": {"id": 2, "name": "Demanda"},
            "status": {"id": 1, "name": "Nova"},
            "updated_on": updated_on,
        }
    )


class Reader:
    def __init__(self) -> None:
        self._projects = [
            SimpleNamespace(
                id=1,
                name="SGLA",
                identifier="sgla",
                description="Licenciamento",
                status=1,
                parent=None,
                updated_on=None,
            ),
            SimpleNamespace(
                id=2,
                name="SISFLORA",
                identifier="sisflora",
                description="Flora",
                status=1,
                parent=None,
                updated_on=None,
            ),
            SimpleNamespace(
                id=3,
                name="Módulo Flora",
                identifier="modulo-flora",
                description="Subprojeto",
                status=1,
                parent={"id": 2, "name": "SISFLORA"},
                updated_on=None,
            ),
        ]
        self.issue_calls: list[dict[str, object]] = []

    def projects(self):
        return self._projects

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def project_details(self, _project_id):
        return SimpleNamespace(enabled_modules=[{"name": "agile"}])

    def project_memberships(self, _project_id):
        return [SimpleNamespace(id=1)]

    def project_versions(self, _project_id):
        return [SimpleNamespace(id=1)]

    def project_categories(self, _project_id):
        return []

    def issues_page(self, **kwargs):
        self.issue_calls.append(kwargs)
        status = kwargs["status_id"]
        tracker = kwargs.get("tracker_id")
        total = 7 if status == "*" else 5 if status == "open" else 2
        if tracker:
            total = 3
        issues = [_issue(4, "2026-08-15T09:00:00Z")] if kwargs["limit"] == 20 else []
        return IssuePage(
            issues=issues,
            total_count=total,
            limit=kwargs["limit"],
            offset=kwargs["offset"],
        )


def test_catalog_paginates_without_issue_n_plus_one() -> None:
    reader = Reader()
    reader._projects *= PROJECT_PAGE_SIZE

    center = ProjectCenterService().catalog(reader, "http://redmine", page=2)

    assert center.page == 2
    assert center.total_pages == 3
    assert len(center.projects) == PROJECT_PAGE_SIZE
    assert center.projects[0].total_demands is None
    assert reader.issue_calls == []


def test_catalog_searches_real_visible_projects() -> None:
    center = ProjectCenterService().catalog(
        Reader(),
        "http://redmine",
        query="sisflora",
    )

    assert [project.identifier for project in center.projects] == ["sisflora"]
    assert center.total_count == 1


def test_detail_uses_limited_counts_and_detects_hierarchy_and_agile() -> None:
    reader = Reader()

    detail = ProjectCenterService().detail(reader, "sisflora", "http://redmine")

    assert detail is not None
    assert detail.project.total_demands == 7
    assert detail.project.open_demands == 5
    assert detail.project.closed_demands == 2
    assert detail.project.pds_demands == 3
    assert detail.project.legacy_demands == 4
    assert [issue.id for issue in detail.issues] == [4]
    assert [project.identifier for project in detail.subprojects] == ["modulo-flora"]
    assert detail.agile_enabled
    assert len(reader.issue_calls) == 4


def test_catalog_returns_friendly_state_when_redmine_is_unavailable() -> None:
    class UnavailableReader:
        def projects(self):
            request = httpx.Request("GET", "http://redmine/projects.json")
            raise httpx.ConnectError("offline", request=request)

    center = ProjectCenterService().catalog(UnavailableReader(), "http://redmine")

    assert not center.available
    assert center.projects == ()
    assert "não foi possível" in center.error_message.lower()
