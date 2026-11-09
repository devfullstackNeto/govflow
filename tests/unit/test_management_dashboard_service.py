from datetime import UTC, datetime, timedelta
from time import perf_counter
from types import SimpleNamespace

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.monitoring.store import MonitorStore
from app.modules.redmine.application.models import Issue, IssuePage
from app.web.services.management_dashboard_service import (
    DashboardFilters,
    ManagementDashboardService,
)
from app.web.services.scoped_redmine_reader import ScopedRedmineReader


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


def test_entry_period_uses_local_midnight_and_ignores_technical_update():
    service = ManagementDashboardService()
    now = datetime(2026, 11, 10, 3, 59, tzinfo=UTC)
    after_midnight = _issue(1, 1, "Nova").model_copy(
        update={"created_on": "2026-11-09T04:00:00Z"}
    )
    previous_day = _issue(2, 1, "Nova").model_copy(
        update={"created_on": "2026-11-09T03:59:59Z", "updated_on": now.isoformat()}
    )
    assert service._apply_filters(
        [previous_day, after_midnight], DashboardFilters(period_days=1), now,
    ) == [after_midnight]


def test_monitor_join_uses_only_current_authorized_issue_and_episode(tmp_path):
    user = CurrentUser(
        "Analista", DemoRole.ANALISTA, demo=False, redmine_user_id=9,
        project_roles=(ProjectRoleAssignment(1, frozenset({DemoRole.ANALISTA})),),
    )
    monitor = MonitorStore(tmp_path / "monitor.sqlite3")
    now = datetime.now(UTC)
    with monitor._central._connect() as db:
        db.executemany(
            "INSERT INTO monitor_issue VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                (1, 1, "Nova", 0, "current", now.isoformat(), 4, None, None, 1,
                 "em acompanhamento", int(now.timestamp())),
                (2, 1, "Bloqueada", 42, "old-owner", now.isoformat(), 4, None, None, 1,
                 "inativa", int(now.timestamp())),
                (3, 2, "Encerrada", 9, "private", now.isoformat(), 4, None, None, 1,
                 "inativa", int(now.timestamp())),
            ),
        )
        db.executemany(
            "INSERT INTO monitor_event VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                ("current-email", "current", 1, 1, 8, 2, 1,
                 "inactivity_escalation", int(now.timestamp()), 1, 1, "resolved"),
                ("previous-email", "previous", 1, 1, 8, 2, 1,
                 "inactivity_escalation", int(now.timestamp()), 1, 1, "resolved"),
            ),
        )
        db.executemany(
            "INSERT INTO monitor_outbox VALUES (?, 'uncertain', 1, 0, 0, NULL, NULL, NULL)",
            [("current-email",), ("previous-email",)],
        )
    data = ManagementDashboardService().build(
        Reader(), user, DashboardFilters(period_days=None),
        settings=SimpleNamespace(
            monitor_project_ids="1,2", notification_store_path=tmp_path / "monitor.sqlite3",
        ),
    )
    assert [issue.id for issue in data.inactive_issues] == [1]
    assert data.portfolio[0].inactive == 1
    metrics = {metric.key: metric.value for metric in data.inactivity}
    assert metrics["monitored"] == metrics["escalations"] == metrics["smtp_uncertain"] == 1
    assert "stale" not in {metric.key for metric in data.process_health}
    filtered = ManagementDashboardService().build(
        Reader(), user, DashboardFilters(period_days=None, inactivity="inactive"),
        settings=SimpleNamespace(
            monitor_project_ids="1,2", notification_store_path=tmp_path / "monitor.sqlite3",
        ),
    )
    assert [issue.id for issue in filtered.issues] == [1]


def test_management_sample_limits_requests_and_matches_global_order():
    size = 15_000
    projects = 178
    now = datetime(2026, 11, 9, tzinfo=UTC)
    grouped = {project: [] for project in range(1, projects + 1)}
    for identifier in range(size, 0, -1):
        project = identifier % projects + 1
        grouped[project].append(_issue(identifier, project, "Nova").model_copy(
            update={"updated_on": (now + timedelta(seconds=identifier)).isoformat()},
        ))

    class PagedReader:
        def __init__(self):
            self.calls = []

        def issues_page(self, project_id, offset, limit, **_):
            self.calls.append((project_id, offset))
            rows = grouped[project_id]
            return IssuePage(
                issues=rows[offset:offset + limit], offset=offset, limit=limit,
                total_count=len(rows),
            )

    provider = PagedReader()
    role = DemoRole.ANALISTA
    user = CurrentUser(
        "Analista", role, demo=False, redmine_user_id=9,
        project_roles=tuple(
            ProjectRoleAssignment(project, frozenset({role})) for project in grouped
        ),
    )
    reader = ScopedRedmineReader(provider, user)
    baseline_started = perf_counter()
    previous = []
    for offset in range(0, 500, 100):
        previous.extend(reader.issues_page(limit=100, offset=offset).issues)
    baseline_elapsed = perf_counter() - baseline_started
    previous_calls = len(provider.calls)
    provider.calls.clear()
    started = perf_counter()
    rows, total = reader.management_sample(500)
    elapsed = perf_counter() - started
    assert total == size
    assert [item.id for item in rows] == list(range(size, size - 500, -1))
    assert [item.id for item in rows] == [item.id for item in previous]
    assert previous_calls == 5 * projects
    assert len(provider.calls) == len(set(provider.calls)) == projects
    print(f"synthetic projects={projects} issues={size} sample={len(rows)} "
          f"before_calls={previous_calls} before_seconds={baseline_elapsed:.4f} "
          f"after_calls={len(provider.calls)} after_seconds={elapsed:.4f}")
