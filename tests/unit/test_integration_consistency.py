import subprocess
import sys
from collections import defaultdict
from time import perf_counter

import httpx
import pytest

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.redmine.application.models import IssuePage
from app.modules.redmine.domain import RedmineIssueUpdateError
from app.modules.redmine.providers.issue_writer import IssueWriter
from app.web.services.management_dashboard_service import (
    DashboardFilters,
    ManagementDashboardService,
)
from app.web.services.operation_ledger import OperationLedger
from tests.unit.test_management_dashboard_service import Reader, _issue


@pytest.mark.parametrize("size", [500, 1000, 5000, 15000])
def test_complete_authorized_aggregation(size):
    from types import SimpleNamespace

    from app.modules.redmine.application.models import Issue

    groups = defaultdict(list)
    calls = []
    for identifier in range(1, size + 1):
        project = (identifier - 1) % 178 + 1
        groups[project].append(Issue(
            id=identifier, subject="Demanda sintética", project={"id": project},
            tracker={"id": 2, "name": "Demanda"}, status={"id": 1, "name": "Nova"},
            created_on="2025-11-01T03:59:00Z", due_date="2025-11-30",
            custom_fields=[{"name": "Área Solicitante", "value": "Piloto"}],
        ))

    class Provider(Reader):
        def demand_options(self):
            return [
                SimpleNamespace(id=p, name=f"Projeto {p}", identifier=str(p))
                for p in range(1, 180)
            ], [], []

        def issues_page(self, project_id, offset, limit, **_):
            calls.append((project_id, offset))
            assert project_id in groups
            rows = groups[project_id]
            return IssuePage(
                issues=rows[offset:offset + limit], offset=offset, limit=limit,
                total_count=len(rows),
            )

    role = DemoRole.ANALISTA
    user = CurrentUser(
        "Sintético", role, demo=False, redmine_user_id=9,
        project_roles=tuple(
            ProjectRoleAssignment(project, frozenset({role})) for project in groups
        ),
    )
    started = perf_counter()
    data = ManagementDashboardService().build(
        Provider(), user, DashboardFilters(period_days=None, area="Piloto"),
    )
    elapsed = perf_counter() - started
    assert data.error is None and data.loaded_count == data.total_available == size
    metrics = {metric.key: metric.value for metric in data.kpis}
    assert metrics["overdue"] == size
    assert [(item.label, item.value) for item in data.distributions["entries"]] == [
        ("2025-10", size),
    ]
    assert len(calls) == len(set(calls)) == 178
    print(f"rows={size} calls={len(calls)} complete={data.loaded_count} seconds={elapsed:.4f}")


@pytest.mark.parametrize("failure", ["duplicate", "empty", "changed_total", "bad_offset"])
def test_incomplete_scan_publishes_no_totals(failure):
    class Provider(Reader):
        def issues_page(self, **query):
            offset = query["offset"]
            first = _issue(1, 1, "Nova")
            count = 2 if failure != "changed_total" or offset == 0 else 3
            items = [first]
            if offset and failure == "empty":
                items = []
            if offset and failure == "bad_offset":
                offset = 0
            return IssuePage(issues=items, offset=offset, limit=100, total_count=count)

    data = ManagementDashboardService().build(
        Provider(), CurrentUser("Demo", DemoRole.GOVERNANCA, demo=True),
        DashboardFilters(period_days=None),
    )
    assert "Consulta incompleta" in data.error
    assert not data.kpis and not data.issues


def test_disconnected_mutation_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request.method)
        raise httpx.ReadTimeout("simulated loss after mutation", request=request)

    with httpx.Client(
        base_url="https://redmine.example.test", transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(RedmineIssueUpdateError, match="Resultado incerto") as failure:
            IssueWriter("https://redmine.example.test", None, client=client).update(
                42, {"notes": "Teste"},
            )
    assert failure.value.uncertain and calls == ["PUT"]


def test_command_reservation_survives_worker_exit(tmp_path):
    path = tmp_path / "commands.sqlite3"
    program = (
        "import sys; from pathlib import Path; "
        "from app.web.services.operation_ledger import OperationLedger; "
        "print(OperationLedger(Path(sys.argv[1])).claim_issue(42))"
    )
    workers = [
        subprocess.Popen([sys.executable, "-c", program, str(path)], stdout=subprocess.PIPE)
        for _ in range(2)
    ]
    outcomes = [worker.communicate(timeout=10)[0].strip() for worker in workers]
    assert sorted(outcomes) == [b"False", b"True"]
    ledger = OperationLedger(path)
    assert not ledger.claim_issue(42)
    ledger.release_issue(42)
    assert ledger.claim_issue(42)
