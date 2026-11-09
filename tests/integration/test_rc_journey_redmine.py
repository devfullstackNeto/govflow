"""Jornada descartável de release candidate contra o Redmine local real."""

import os
from uuid import uuid4

import pytest

from app.infrastructure.configuration import ConfigManager
from app.modules.identity import CurrentUser, DemoRole
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter
from app.web.services.demand_traceability_service import DemandTraceabilityService
from app.web.services.notification_service import NotificationService
from app.web.services.workflow_progress_service import WorkflowProgressService

pytestmark = pytest.mark.redmine_integration


@pytest.mark.skipif(
    os.getenv("GOVFLOW_RUN_RC_JOURNEY") != "1",
    reason="A jornada real de escrita exige GOVFLOW_RUN_RC_JOURNEY=1.",
)
def test_disposable_release_candidate_journey(tmp_path):
    settings = ConfigManager().load()
    assert settings.redmine_url and settings.redmine_api_key and settings.redmine_tracker_id
    reader = RedmineReadService(
        RedmineProvider(RedmineClient(settings.redmine_url, settings.redmine_api_key))
    )
    writer = IssueWriter(settings.redmine_url, settings.redmine_api_key)
    project = next(
        project for project in reader.projects() if "piloto" in project.identifier.casefold()
    )
    assignee = next(
        membership.user
        for membership in reader.project_memberships(project.id)
        if membership.user is not None
    )
    statuses = {status.name: status.id for status in reader.statuses()}
    created = writer.create(
        {
            "project_id": project.id,
            "tracker_id": settings.redmine_tracker_id,
            "assigned_to_id": assignee.id,
            "subject": f"[GOVFLOW-RC] Jornada descartável {uuid4().hex[:8]}",
            "description": "Demanda descartável da homologação GovFlow 1.0.",
        }
    )
    issue_id = created.id
    assert issue_id != 17007
    print(f"GOVFLOW_RC_JOURNEY_ISSUE={issue_id}")
    notifications = NotificationService(tmp_path / "notifications.sqlite3")
    visited = []

    def move(status: str, note: str):
        writer.update(issue_id, {"status_id": statuses[status], "notes": note})
        issue = reader.issue(issue_id)
        assert issue.status["name"] == status
        assert issue.journals and any(
            note in str(journal.get("notes") or "") for journal in issue.journals
        )
        notifications.sync_issue(reader, issue, demo=False)
        visited.append(status)
        return issue

    issue = reader.issue(issue_id)
    assert issue.status["name"] == "Nova"
    visited.append("Nova")
    writer.upload_and_attach(
        issue_id,
        b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF",
        "evidencia-rc-registro.pdf",
        content_type="application/pdf",
        description="GovFlow Evidence | origin=Etapa Registro",
        notes="Evidência externa da etapa Registro.",
    )
    move("Em Triagem", "Triagem da jornada RC.")
    move("Em Análise", "Análise da jornada RC.")
    workflow = RedmineWorkflowService(writer, reader)
    operator = CurrentUser("Homologação GovFlow", DemoRole.ADMINISTRADOR)
    complemented = workflow.transition(
        issue_id, operator, "request_complement", "Complementar contexto da demanda."
    ).issue
    assert complemented.status["name"] == "Em Complementação"
    visited.append("Em Complementação")
    resumed_triage = workflow.transition(
        issue_id, operator, "complement_demand", "Contexto da demanda complementado."
    ).issue
    assert resumed_triage.status["name"] == "Em Triagem"
    visited.append("Em Triagem")
    move("Em Análise", "Análise após complementação.")
    for status in (
        "Priorizada", "Planejada", "Em Execução",
    ):
        move(status, f"Etapa {status} da jornada RC.")
    blocked = workflow.transition(
        issue_id, operator, "block", "Bloqueio controlado da jornada RC."
    ).issue
    assert blocked.status["name"] == "Bloqueada"
    visited.append("Bloqueada")
    resumed = workflow.transition(
        issue_id, operator, "resume_execution", "Impedimento resolvido na jornada RC."
    ).issue
    assert resumed.status["name"] == "Em Execução"
    visited.append("Em Execução")
    for status in (
        "Em Validação Técnica", "Em Homologação", "Pronta para Implantação",
        "Implantada", "Em Recebimento", "Encerrada",
    ):
        issue = move(status, f"Etapa {status} da jornada RC.")
    assert issue.attachments and sum(
        attachment.filename == "evidencia-rc-registro.pdf"
        for attachment in issue.attachments
    ) == 1
    workflow_view = WorkflowProgressService().build(issue, reader.statuses())
    trace = DemandTraceabilityService().build(issue, workflow_view)
    assert len(trace.stages) == 12
    assert [stage["title"] for stage in trace.stages] == [
        "Registro", "Triagem", "Análise", "Priorização", "Planejamento",
        "Execução", "Validação Técnica", "Homologação", "Implantação",
        "Produção / Monitoramento", "Recebimento", "Encerramento",
    ]
    assert sum(
        evidence.filename == "evidencia-rc-registro.pdf"
        for evidence in trace.stages[0]["evidence"]
    ) == 1
    assert not any(
        evidence.filename == "evidencia-rc-registro.pdf"
        for evidence in trace.unassigned_evidence
    )
    assert visited[0] == "Nova" and visited[-1] == "Encerrada"
