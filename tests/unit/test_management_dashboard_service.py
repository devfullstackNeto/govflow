from types import SimpleNamespace

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.redmine.application.models import Issue, IssuePage
from app.web.services.management_dashboard_service import (
    DashboardFilters,
    ManagementDashboardService,
)


def _issue(identifier: int, project_id: int, status: str, *, assigned: bool = True):
    return Issue.model_validate(
        {
            "id": identifier,
            "subject": f"Demanda {identifier}",
            "project": {"id": project_id, "name": f"Projeto {project_id}"},
            "tracker": {"id": 2, "name": "Demanda"},
            "status": {"id": identifier, "name": status},
            "priority": {"id": 3, "name": "Alta"},
            "assigned_to": {"id": 9, "name": "Pessoa"} if assigned else None,
            "created_on": "2026-09-01T10:00:00Z",
            "updated_on": "2026-09-20T10:00:00Z",
            "custom_fields": [
                {"name": "Área Solicitante", "value": "Licenciamento"},
                {"name": "Risco", "value": "Alto"},
                {"name": "Critérios de Aceite", "value": "Critério real"},
            ],
        }
    )


class Reader:
    projects = (
        SimpleNamespace(id=1, name="Projeto 1", identifier="p1"),
        SimpleNamespace(id=2, name="Projeto 2", identifier="p2"),
    )

    def demand_options(self):
        return (
            list(self.projects),
            [SimpleNamespace(id=3, name="Alta")],
            [
                SimpleNamespace(id=1, name="Nova"),
                SimpleNamespace(id=2, name="Bloqueada"),
                SimpleNamespace(id=3, name="Encerrada"),
            ],
        )

    def users(self):
        return [SimpleNamespace(id=9, firstname="Pessoa", lastname="Responsável")]

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def issues_page(self, **kwargs):
        issues = [
            _issue(1, 1, "Nova", assigned=False),
            _issue(2, 1, "Bloqueada"),
            _issue(3, 2, "Encerrada"),
        ]
        if kwargs.get("project_id") is not None:
            issues = [item for item in issues if item.project["id"] == kwargs["project_id"]]
        return IssuePage(
            issues=issues if kwargs["offset"] == 0 else [],
            total_count=len(issues),
            limit=kwargs["limit"],
            offset=kwargs["offset"],
        )


def test_management_dashboard_uses_real_redmine_issues_and_marks_history_insufficient():
    data = ManagementDashboardService().build(
        Reader(),
        CurrentUser("Governança", DemoRole.GOVERNANCA, demo=True),
        DashboardFilters(period_days=None),
    )

    metrics = {metric.key: metric for metric in data.kpis}
    flow = {metric.key: metric for metric in data.flow_metrics}
    assert metrics["total"].value == 3
    assert metrics["blocked"].value == 1
    assert metrics["unassigned"].value == 1
    assert flow["wip"].value == 2
    assert flow["lead_time"].display == "dados insuficientes"
    assert data.distributions["project"][0].label == "Projeto 1"
    assert data.portfolio[0].identifier == "p1"


def test_real_identity_limits_dashboard_to_membership_projects():
    user = CurrentUser(
        "Analista",
        DemoRole.ANALISTA,
        demo=False,
        redmine_user_id=9,
        project_roles=(ProjectRoleAssignment(1, frozenset({DemoRole.ANALISTA})),),
    )

    data = ManagementDashboardService().build(
        Reader(),
        user,
        DashboardFilters(period_days=None),
    )

    assert {int(issue.project["id"]) for issue in data.issues} == {1}
    assert data.total_available == 2
    assert data.global_scope is False
    assert data.scope_label == "Projetos associados às memberships do usuário"


def test_filters_affect_every_projection_coherently():
    data = ManagementDashboardService().build(
        Reader(),
        CurrentUser("Governança", DemoRole.GOVERNANCA, demo=True),
        DashboardFilters(period_days=None, project_id=2),
    )

    assert data.loaded_count == 1
    assert {item.label for item in data.distributions["project"]} == {"Projeto 2"}
    assert data.portfolio[0].identifier == "p2"
