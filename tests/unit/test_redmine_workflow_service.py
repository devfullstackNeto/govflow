import json

import httpx
import pytest

from app.modules.identity import CurrentUser, DemoRole
from app.modules.redmine.application.gate_service import GateService
from app.modules.redmine.application.models import Issue, IssueStatus
from app.modules.redmine.application.workflow_service import (
    RedmineWorkflowService,
    WorkflowTransitionError,
)
from app.modules.redmine.providers.issue_writer import IssueWriter


class Reader:
    def __init__(self) -> None:
        self.issue_calls = 0
        self.confirm_transition = True

    def demand_options(self):
        return [], [], [IssueStatus(id=7, name="Em Triagem")]

    def issue(self, issue_id: int) -> Issue:
        self.issue_calls += 1
        status = (
            {"name": "Nova"}
            if self.issue_calls == 1 or not self.confirm_transition
            else {"id": 7, "name": "Em Triagem"}
        )
        return Issue(
            id=issue_id,
            subject="Confirmada",
            project={"name": "PDS"},
            status=status,
            description="Descrição suficiente.",
            custom_fields=[{"name": "Área Solicitante", "value": "CSTI"}],
        )


def _writer(handler) -> IssueWriter:
    client = httpx.Client(
        base_url="https://redmine.example",
        transport=httpx.MockTransport(handler),
    )
    return IssueWriter("https://redmine.example", "key", client)


def test_transition_resolves_status_by_configured_name_and_rereads() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(204)

    reader = Reader()
    result = RedmineWorkflowService(
        _writer(handler),
        reader,
        {"Registrada": ("Nova",), "Em Triagem": ("Em Triagem",)},
        {"Registrada": ("Em Triagem",)},
        GateService({"G1": {"name": "G1", "requirements": ["description", "requester_area"]}}),
    ).transition(18, CurrentUser("Ana", DemoRole.ANALISTA), "triage")

    assert result.issue.status["name"] == "Em Triagem"
    assert result.target_status_id == 7
    assert reader.issue_calls == 2
    assert requests[0].method == "PUT"
    assert json.loads(requests[0].content) == {"issue": {"status_id": 7}}


def test_transition_rejects_unauthorized_or_unmapped_state() -> None:
    service = RedmineWorkflowService(
        _writer(lambda request: httpx.Response(204)),
        Reader(),
        {"Registrada": ("Nova",), "Em Triagem": ("Ausente",)},
        {"Registrada": ("Em Triagem",)},
        GateService({"G1": {"name": "G1", "requirements": ["description", "requester_area"]}}),
    )
    with pytest.raises(PermissionError):
        service.transition(18, CurrentUser("Ana", DemoRole.DEMANDANTE), "triage")
    with pytest.raises(WorkflowTransitionError, match="encontrado"):
        service.transition(18, CurrentUser("Ana", DemoRole.ANALISTA), "triage")


def test_transition_fails_when_redmine_does_not_confirm_target_status() -> None:
    reader = Reader()
    reader.confirm_transition = False
    service = RedmineWorkflowService(
        _writer(lambda request: httpx.Response(204)),
        reader,
        {"Registrada": ("Nova",), "Em Triagem": ("Em Triagem",)},
        {"Registrada": ("Em Triagem",)},
        GateService({"G1": {"name": "G1", "requirements": ["description", "requester_area"]}}),
    )
    with pytest.raises(WorkflowTransitionError, match="não confirmou"):
        service.transition(18, CurrentUser("Ana", DemoRole.ANALISTA), "triage")
