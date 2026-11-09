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
            tracker={"id": 2, "name": "Demanda"},
            status=status,
            description="Descrição suficiente.",
            custom_fields=[{"id": 1, "name": "Área Solicitante", "value": "CSTI"}],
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


def test_transition_rejects_legacy_issue_before_writing() -> None:
    requests: list[httpx.Request] = []

    class LegacyReader(Reader):
        def issue(self, issue_id: int) -> Issue:
            return Issue(
                id=issue_id,
                subject="Histórico",
                project={"name": "Legado"},
                tracker={"id": 10_002, "name": "Demanda [LEGADO]"},
                status={"id": 10_001, "name": "Nova [LEGADO]"},
            )

    service = RedmineWorkflowService(
        _writer(lambda request: requests.append(request) or httpx.Response(204)),
        LegacyReader(),
    )

    with pytest.raises(WorkflowTransitionError, match="legado SEMA"):
        service.transition(18, CurrentUser("Ana", DemoRole.ANALISTA), "triage")
    assert requests == []


@pytest.mark.parametrize(
    ("origin", "origin_state"),
    [
        ("Em Análise", "Em Análise / Refinamento"),
        ("Priorizada", "Priorizada / Backlog"),
        ("Planejada", "Planejada / Autorizada"),
    ],
)
def test_suspension_resumes_only_to_its_journal_origin(
    origin: str, origin_state: str
) -> None:
    identifiers = {"Em Análise": 9, "Priorizada": 10, "Planejada": 11, "Suspensa": 19}
    writes: list[dict[str, object]] = []

    class SuspensionReader:
        current = origin
        journals: list[dict[str, object]] = []

        def demand_options(self):
            return [], [], [
                IssueStatus(id=identifier, name=name)
                for name, identifier in identifiers.items()
            ]

        def issue(self, issue_id: int) -> Issue:
            return Issue(
                id=issue_id,
                subject="Teste descartável",
                project={"id": 1197, "name": "SEMA"},
                tracker={"id": 2, "name": "Demanda"},
                status={"id": identifiers[self.current], "name": self.current},
                assigned_to={"id": 1377, "name": "Analista responsável"},
                journals=self.journals,
            )

    reader = SuspensionReader()

    def handler(request: httpx.Request) -> httpx.Response:
        changes = json.loads(request.content)["issue"]
        writes.append(changes)
        previous = reader.current
        reader.current = next(
            name for name, identifier in identifiers.items()
            if identifier == changes["status_id"]
        )
        reader.journals.append(
            {
                "created_on": "2026-10-14T10:00:00Z",
                "user": {"name": "Ana"},
                "notes": changes["notes"],
                "details": [
                    {
                        "property": "attr",
                        "name": "status_id",
                        "old_value": str(identifiers[previous]),
                        "new_value": str(identifiers[reader.current]),
                    }
                ],
            }
        )
        return httpx.Response(204)

    service = RedmineWorkflowService(_writer(handler), reader)
    user = CurrentUser("Ana", DemoRole.ADMINISTRADOR)
    service.transition(99, user, "suspend_demand", "Aguardar deliberação")
    assert reader.current == "Suspensa"
    assert f"Macroetapa de origem: {origin_state}" in writes[0]["notes"]
    assert "Motivo da suspensão: Aguardar deliberação" in writes[0]["notes"]
    assert "assigned_to_id" not in writes[0]

    with pytest.raises(WorkflowTransitionError, match="não está vinculada"):
        service.transition(
            99,
            user,
            "resume_demand",
            "Deliberação concluída",
            evidence_applicable=True,
            evidence_reference="inexistente.pdf",
        )
    assert len(writes) == 1

    service.transition(99, user, "resume_demand", "Deliberação concluída")
    assert reader.current == origin
    assert writes[1]["status_id"] == identifiers[origin]
    assert "Motivo da retomada: Deliberação concluída" in writes[1]["notes"]
    assert "Responsável pela decisão: Ana" in writes[1]["notes"]
    assert "assigned_to_id" not in writes[1]


def test_resume_refuses_missing_origin_without_writing() -> None:
    requests: list[httpx.Request] = []

    class SuspendedReader:
        def demand_options(self):
            return [], [], [IssueStatus(id=19, name="Suspensa")]

        def issue(self, issue_id: int) -> Issue:
            return Issue(
                id=issue_id,
                subject="Sem histórico",
                project={"id": 1197, "name": "SEMA"},
                tracker={"id": 2, "name": "Demanda"},
                status={"id": 19, "name": "Suspensa"},
                journals=[],
            )

    service = RedmineWorkflowService(
        _writer(lambda request: requests.append(request) or httpx.Response(204)),
        SuspendedReader(),
    )
    with pytest.raises(WorkflowTransitionError, match="origem da suspensão"):
        service.transition(
            99, CurrentUser("Ana", DemoRole.ADMINISTRADOR),
            "resume_demand", "Deliberação concluída",
        )
    assert requests == []
