from types import SimpleNamespace

import httpx
import pytest

from app.modules.redmine.application.project_demand_options_service import (
    ProjectDemandOptionsService,
    ProjectNotFoundError,
)


class Reader:
    def demand_options(self):
        return (
            [SimpleNamespace(id=1), SimpleNamespace(id=2)],
            [SimpleNamespace(id=10, name="Normal", is_default=True)],
            [],
        )

    def trackers(self):
        return [
            SimpleNamespace(id=3, name="Demanda"),
            SimpleNamespace(id=4, name="Defeito"),
        ]

    def users(self):
        return [SimpleNamespace(id=7, firstname="Ana", login="ana")]

    def project_details(self, project_id):
        trackers = [SimpleNamespace(id=3, name="Demanda")] if project_id == 1 else []
        return SimpleNamespace(
            trackers=trackers,
            issue_custom_fields=[SimpleNamespace(id=20)],
        )

    def project_memberships(self, project_id):
        user = SimpleNamespace(id=7, name="Ana") if project_id == 1 else None
        return [SimpleNamespace(user=user, group=None)]

    def custom_fields(self):
        return [
            SimpleNamespace(
                id=20,
                name="Área Solicitante",
                field_format="string",
                customized_type="issue",
                visible=True,
            ),
            SimpleNamespace(
                id=21,
                name="Global",
                field_format="string",
                customized_type="issue",
                visible=True,
            ),
        ]

    def project_categories(self, _project_id):
        return [SimpleNamespace(id=30, name="Evoluções")]

    def project_versions(self, _project_id):
        return [SimpleNamespace(id=40, name="Sprint SEMA", status="open")]


def test_project_options_confirms_trackers_members_and_custom_fields() -> None:
    options = ProjectDemandOptionsService().build(Reader(), 1)

    assert options.project_id == 1
    assert [tracker.id for tracker in options.trackers] == [3]
    assert [assignee.id for assignee in options.assignees] == [7]
    assert [field.id for field in options.custom_fields] == [20]
    assert options.compatibility.trackers_confirmed is True
    assert options.compatibility.assignees_confirmed is True
    assert options.compatibility.custom_fields_confirmed is True
    assert options.categories[0].name == "Evoluções"
    assert options.versions[0].name == "Sprint SEMA"


def test_project_options_can_differ_between_projects() -> None:
    options = ProjectDemandOptionsService().build(Reader(), 2)

    assert [tracker.id for tracker in options.trackers] == [3, 4]
    assert options.compatibility.trackers_confirmed is False
    assert any("trackers=[]" in warning for warning in options.warnings)
    assert options.assignees == []


def test_project_options_rejects_unknown_project() -> None:
    with pytest.raises(ProjectNotFoundError):
        ProjectDemandOptionsService().build(Reader(), 999)


def test_project_options_falls_back_when_api_cannot_confirm_compatibility() -> None:
    class FallbackReader(Reader):
        def project_details(self, _project_id):
            raise httpx.ConnectError("unavailable")

        def project_memberships(self, _project_id):
            raise httpx.ConnectError("unavailable")

    options = ProjectDemandOptionsService().build(FallbackReader(), 1)

    assert [tracker.id for tracker in options.trackers] == [3, 4]
    assert [assignee.id for assignee in options.assignees] == [7]
    assert options.custom_fields == []
    assert options.compatibility.trackers_confirmed is False
    assert options.compatibility.assignees_confirmed is False
    assert options.compatibility.custom_fields_confirmed is False
    assert any("não foi possível confirmar" in warning.lower() for warning in options.warnings)
