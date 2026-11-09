from types import SimpleNamespace

import httpx

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.web.services.demand_center_service import DemandCenterService, DemandFilters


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
        return SimpleNamespace(
            issues=[
                SimpleNamespace(
                    id=9,
                    subject="Portal",
                    project={"name": "PDS"},
                    tracker={"name": "Demanda"},
                    status={"name": "Nova"},
                    priority={"name": "Normal"},
                    assigned_to={"name": "Ana"},
                    author={"name": "Carlos"},
                    created_on="2026-08-11T10:00:00Z",
                    updated_on="2026-08-11T11:00:00Z",
                )
            ],
            total_count=30,
        )

    def issue(self, _issue_id):
        return SimpleNamespace(
            id=9,
            subject="Portal",
            project={"name": "PDS"},
            tracker={"name": "Demanda"},
            status={"name": "Nova"},
            priority={"name": "Normal"},
            assigned_to={"name": "Ana"},
            author={"name": "Carlos"},
            created_on="2026-08-11T10:00:00Z",
            updated_on="2026-08-11T11:00:00Z",
            description="Descrição real",
            custom_fields=[{"name": "Sistema", "value": "GovFlow"}],
            journals=[
                {
                    "created_on": "2026-08-11T11:00:00Z",
                    "user": {"name": "Ana"},
                    "notes": "Comentário",
                    "details": [{"property": "status_id", "old_value": "1", "new_value": "2"}],
                }
            ],
        )


def test_list_uses_paginated_combined_filters_and_preserves_query() -> None:
    reader = Reader()
    filters = DemandFilters(
        project_id=1,
        tracker_id=4,
        priority_id=2,
        assigned_to_id=5,
        status="open",
        page=2,
    )

    data = DemandCenterService().list(reader, filters, "https://redmine.example")

    assert reader.kwargs["offset"] == 25
    assert reader.kwargs["project_id"] == 1
    assert reader.kwargs["status_id"] == "open"
    assert reader.kwargs["tracker_id"] == 4
    assert reader.kwargs["priority_id"] == 2
    assert reader.kwargs["assigned_to_id"] == 5
    assert data.issues[0].redmine_url == "https://redmine.example"
    assert data.total_pages == 2
    assert data.previous_query and "project_id=1" in data.previous_query
    assert data.previous_query and "page=1" not in data.previous_query


def test_list_uses_server_side_subject_filter() -> None:
    class TextReader(Reader):
        def issues_page(self, **kwargs):
            self.kwargs = kwargs
            issue = SimpleNamespace(
                id=9,
                subject="Portal de Demandas",
                project={"name": "PDS"},
                tracker={"name": "Demanda"},
                status={"name": "Nova"},
            )
            return SimpleNamespace(issues=[issue], total_count=1)

    reader = TextReader()
    data = DemandCenterService().list(
        reader,
        DemandFilters(text="demandas"),
        "https://redmine.example",
    )

    assert reader.kwargs["limit"] == 25
    assert reader.kwargs["subject"] == "~demandas"
    assert data.total_count == 1
    assert data.issues[0].subject == "Portal de Demandas"


def test_detail_transforms_custom_fields_and_journals() -> None:
    detail = DemandCenterService().detail(Reader(), 9, "https://redmine.example")

    assert detail.status_code == 200
    assert detail.issue and detail.issue.custom_fields == [("Sistema", "GovFlow")]
    assert detail.issue and detail.issue.journals[0].user == "Ana"
    assert detail.issue and "status_id: 1 → 2" in detail.issue.journals[0].changes


def test_legacy_detail_skips_pds_workflow_and_checklists() -> None:
    class LegacyReader(Reader):
        def issue(self, _issue_id):
            issue = super().issue(_issue_id)
            issue.tracker = {"id": 10_004, "name": "Tarefa [LEGADO]"}
            issue.status = {"id": 10_001, "name": "Aberta [LEGADO]"}
            issue.relations = [{"issue_id": 9, "issue_to_id": 12, "relation_type": "relates"}]
            return issue

    detail = DemandCenterService().detail(
        LegacyReader(),
        9,
        "https://redmine.example",
    )

    assert detail.issue and detail.issue.classification == "LEGADO SEMA"
    assert detail.workflow is None
    assert detail.checklists == []
    assert detail.issue and detail.issue.relations[0].issue_id == 12


def test_list_returns_sanitized_error_when_redmine_is_unavailable() -> None:
    class UnavailableReader(Reader):
        def demand_options(self):
            raise httpx.ConnectError("unavailable")

    data = DemandCenterService().list(
        UnavailableReader(), DemandFilters(), "https://redmine.example"
    )

    assert data.error == "Não foi possível consultar as demandas no Redmine."
    assert data.issues == []


def test_personal_demands_combine_author_and_assignee_without_duplicates() -> None:
    class PersonalReader(Reader):
        def __init__(self) -> None:
            super().__init__()
            self.calls = []

        def issues_page(self, **kwargs):
            self.calls.append(kwargs)
            result = super().issues_page(**kwargs)
            result.total_count = 1
            return result

    reader = PersonalReader()
    user = CurrentUser(
        "Ana",
        DemoRole.DEMANDANTE,
        demo=False,
        redmine_user_id=5,
        login="ana",
        project_roles=(
            ProjectRoleAssignment(1, frozenset({DemoRole.DEMANDANTE})),
        ),
    )

    data = DemandCenterService().personal(reader, user, "https://redmine.example")

    assert data.total_count == 1
    assert data.issues[0].id == 9
    assert reader.calls[0]["author_id"] == 5
    assert reader.calls[1]["assigned_to_id"] == 5
    assert all(call["tracker_id"] == "4" for call in reader.calls)
