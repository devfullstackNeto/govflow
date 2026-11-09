from datetime import UTC, datetime

from app.modules.redmine.application.models import Issue, IssueStatus
from app.web.services.demand_health_service import DemandHealthService
from app.web.services.process_document_service import ProcessDocumentService
from app.web.services.workflow_progress_service import WorkflowProgressService


def _issue(status: str, journals: list[dict]) -> Issue:
    status_ids = {"Nova": 1, "Em Triagem": 2, "Em Complementação": 3, "Bloqueada": 4}
    return Issue(
        id=42,
        subject="Demanda de teste",
        project={"id": 1197, "name": "Piloto"},
        tracker={"id": 2, "name": "Demanda"},
        status={"id": status_ids[status], "name": status},
        assigned_to={"id": 5, "name": "Analista"},
        author={"id": 6, "name": "Demandante"},
        description="Problema confirmado",
        created_on="2026-10-01T12:00:00Z",
        due_date="2026-10-10",
        custom_fields=[{"id": 1, "name": "Área Solicitante", "value": "Área A"}],
        journals=journals,
        attachments=[],
    )


def _status_change(old: int, new: int, when: str) -> dict:
    return {
        "created_on": when,
        "user": {"name": "Analista"},
        "details": [
            {
                "property": "attr",
                "name": "status_id",
                "old_value": str(old),
                "new_value": str(new),
            }
        ],
    }


def test_health_uses_confirmed_status_intervals_and_official_deadline() -> None:
    issue = _issue(
        "Em Triagem",
        [
            _status_change(1, 2, "2026-10-02T12:00:00Z"),
            _status_change(2, 3, "2026-10-03T12:00:00Z"),
            _status_change(3, 2, "2026-10-04T18:00:00Z"),
        ],
    )
    statuses = [
        IssueStatus(id=1, name="Nova"),
        IssueStatus(id=2, name="Em Triagem"),
        IssueStatus(id=3, name="Em Complementação"),
    ]
    workflow = WorkflowProgressService().build(issue, statuses)

    health = DemandHealthService().build(
        issue,
        workflow,
        ProcessDocumentService().catalog(issue),
        {"data desejada para atendimento": "2026-10-08"},
        now=datetime(2026, 10, 12, 18, tzinfo=UTC),
    )

    assert health.stage == "Triagem"
    assert health.responsible == "Analista"
    assert health.expected_role == "Analista CSTI"
    assert health.requested_date == "2026-10-08"
    assert health.due_date == "2026-10-10"
    assert health.stage_due_date is None
    assert health.overdue is True
    assert health.time_in_state == "8 d 0 h"
    assert health.time_in_complementation == "1 d 6 h"
    assert health.time_blocked is None
    assert health.pending_documents


def test_health_does_not_invent_entry_time_for_later_status_without_journal() -> None:
    issue = _issue("Bloqueada", [])
    issue.due_date = None
    workflow = WorkflowProgressService().build(issue, [IssueStatus(id=4, name="Bloqueada")])

    health = DemandHealthService().build(
        issue,
        workflow,
        ProcessDocumentService().catalog(issue),
        {},
        now=datetime(2026, 10, 12, 18, tzinfo=UTC),
    )

    assert health.time_in_state is None
    assert health.time_blocked is None
    assert health.overdue is None
    assert health.due_date is None


def test_health_reads_suggested_complement_deadline_without_creating_one() -> None:
    event = _status_change(2, 3, "2026-10-03T12:00:00Z")
    event["notes"] = "Prazo sugerido para resposta: 2026-10-05"
    issue = _issue("Em Complementação", [event])
    workflow = WorkflowProgressService().build(
        issue,
        [IssueStatus(id=2, name="Em Triagem"), IssueStatus(id=3, name="Em Complementação")],
    )

    health = DemandHealthService().build(
        issue,
        workflow,
        ProcessDocumentService().catalog(issue),
        {},
        now=datetime(2026, 10, 6, 18, tzinfo=UTC),
    )

    assert health.stage_due_date == "2026-10-05"
    assert health.stage_overdue is True
    assert health.time_in_complementation == "3 d 6 h"
