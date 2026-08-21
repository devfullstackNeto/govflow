from types import SimpleNamespace

from app.application.dto.runtime import CheckResult
from app.web.services.dashboard_service import DashboardService


def _issue(identifier: int, status: int, status_name: str, project: str, priority: str):
    return SimpleNamespace(
        id=identifier,
        subject=f"Demanda {identifier}",
        status={"id": status, "name": status_name},
        project={"name": project},
        priority={"name": priority},
        assigned_to=None,
    )


class Reader:
    def __init__(self, issues):
        self._issues = issues

    def overview(self):
        return SimpleNamespace(projects=2, users=3, trackers=4, statuses=2)

    def issues(self):
        return self._issues

    def demand_options(self):
        projects = [SimpleNamespace(name="PDS"), SimpleNamespace(name="Portal")]
        priorities = []
        statuses = [SimpleNamespace(id=2, is_closed=True)]
        return projects, priorities, statuses


def test_dashboard_service_aggregates_real_data_and_limits_recent_issues() -> None:
    issues = [
        _issue(
            index,
            1 if index < 11 else 2,
            "Nova" if index < 11 else "Encerrada",
            "PDS",
            "Alta",
        )
        for index in range(12)
    ]
    data = DashboardService().build(
        Reader(issues),
        [CheckResult("Git", True, "OK")],
        "http://redmine",
    )

    assert data.cards["Demandas"] == "12"
    assert data.cards["Abertas"] == "11"
    assert data.cards["Encerradas"] == "1"
    assert len(data.issues) == 10
    assert data.charts["status"] == {"Nova": 11, "Encerrada": 1}
    assert data.charts["project"] == {"PDS": 12}
    assert data.charts["priority"] == {"Alta": 12}
    assert data.redmine_url == "http://redmine"


def test_dashboard_service_returns_empty_state_without_reader() -> None:
    data = DashboardService().build(None, [])

    assert data.error == "Redmine não configurado."
    assert data.charts == {"status": {}, "project": {}, "priority": {}}


def test_dashboard_service_handles_redmine_failure() -> None:
    class FailingReader:
        def overview(self):
            raise RuntimeError("offline")

    data = DashboardService().build(FailingReader(), [])

    assert data.error == "Dados indisponíveis: offline"
