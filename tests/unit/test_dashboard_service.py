from types import SimpleNamespace

import httpx

from app.application.dto.runtime import CheckResult
from app.web.services.dashboard_service import DashboardService


def _issue(identifier: int, status_name: str = "Nova"):
    return SimpleNamespace(
        id=identifier,
        subject=f"Demanda {identifier}",
        status={"id": 1, "name": status_name},
        project={"name": "PDS"},
        priority={"name": "Alta"},
        assigned_to=None,
    )


class Reader:
    def overview(self):
        return SimpleNamespace(projects=2, users=3, trackers=5, statuses=19)

    def demand_options(self):
        projects = [SimpleNamespace(name="PDS", identifier="pds", description="")]
        statuses = [SimpleNamespace(id=1, name="Nova", is_closed=False)]
        return projects, [], statuses

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def issues_page(self, **kwargs):
        if kwargs["limit"] == 10:
            return SimpleNamespace(issues=[_issue(index) for index in range(10)])
        if kwargs["limit"] == 100:
            return SimpleNamespace(issues=[_issue(1), _issue(2, "Em Execução")])
        status = kwargs["status_id"]
        tracker = kwargs.get("tracker_id")
        total = 12 if status == "*" else 11 if status == "open" else 1
        if tracker:
            total = 4
        return SimpleNamespace(issues=[], total_count=total)


def test_dashboard_service_uses_exact_counts_and_limited_recent_issues() -> None:
    data = DashboardService().build(
        Reader(),
        [CheckResult("Git", True, "OK")],
        "http://redmine",
    )

    assert data.cards["Demandas"] == "12"
    assert data.cards["Abertas"] == "11"
    assert data.cards["Encerradas"] == "1"
    assert data.cards["PDS 2.0"] == "4"
    assert data.cards["Legado SEMA"] == "8"
    assert len(data.issues) == 10
    assert data.charts["status"] == {"Nova": 1, "Em Execução": 1}
    assert data.charts["project"] == {"PDS": 2}
    assert data.charts["priority"] == {"Alta": 2}
    assert data.redmine_url == "http://redmine"


def test_dashboard_service_returns_empty_state_without_reader() -> None:
    data = DashboardService().build(None, [])

    assert data.error == "Redmine não configurado."
    assert data.charts == {"status": {}, "project": {}, "priority": {}}


def test_dashboard_service_sanitizes_redmine_failure() -> None:
    class FailingReader:
        def overview(self):
            request = httpx.Request("GET", "http://redmine/issues.json")
            raise httpx.ConnectError("secret backend detail", request=request)

    data = DashboardService().build(FailingReader(), [])

    assert data.error == "Não foi possível consultar os indicadores no Redmine."
    assert "secret" not in data.error
