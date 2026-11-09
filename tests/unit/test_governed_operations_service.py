import httpx
import pytest

from app.modules.identity import CurrentUser, DemoRole
from app.modules.redmine.application.gate_service import GateService
from app.modules.redmine.application.governed_operations_service import (
    GovernedOperationsService,
)
from app.modules.redmine.application.models import Issue, IssueStatus
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.modules.redmine.providers.issue_writer import IssueWriter


class Reader:
    def __init__(self) -> None:
        self.issue_calls = 0

    def demand_options(self):
        return [], [], [IssueStatus(id=11, name="Cancelada"), IssueStatus(id=12, name="Duplicada")]

    def issue(self, issue_id: int) -> Issue:
        if issue_id == 18:
            self.issue_calls += 1
        return Issue(
            id=issue_id,
            subject="Demanda",
            project={"name": "PDS"},
            tracker={"id": 2, "name": "Demanda"},
            status={"name": "Nova"} if self.issue_calls == 1 else {"id": 12, "name": "Duplicada"},
            custom_fields=[{"id": 1, "name": "Área Solicitante", "value": "CSTI"}],
        )


def _operations(requests: list[httpx.Request]) -> GovernedOperationsService:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(204)

    writer = IssueWriter(
        "https://redmine.example",
        "key",
        httpx.Client(base_url="https://redmine.example", transport=httpx.MockTransport(handler)),
    )
    workflow = RedmineWorkflowService(
        writer,
        Reader(),
        {
            "Registrada": ("Nova",),
            "Cancelada": ("Cancelada",),
            "Duplicada": ("Duplicada",),
        },
        {"Registrada": ("Cancelada", "Duplicada")},
        GateService({}),
    )
    return GovernedOperationsService(workflow)


@pytest.mark.parametrize(
    "operation",
    ["cancel", "block", "request_complement", "complement_demand", "reject", "reopen"],
)
def test_governed_operations_require_reason(operation: str) -> None:
    operations = _operations([])
    user = CurrentUser("Rui", DemoRole.ADMINISTRADOR)
    with pytest.raises(ValueError, match="justificativa"):
        getattr(operations, operation)(18, user, "")


def test_duplicate_requires_related_issue_and_creates_official_relation() -> None:
    requests: list[httpx.Request] = []
    operations = _operations(requests)
    user = CurrentUser("Rui", DemoRole.ADMINISTRADOR)
    with pytest.raises(ValueError, match="original"):
        operations.mark_duplicate(18, user, None, "Mesma necessidade")

    operations.mark_duplicate(18, user, 17, "Mesma necessidade")

    assert [request.url.path for request in requests] == [
        "/issue_relations.json",
        "/issues/18.json",
    ]
