"""Homologação opt-in da regra Suspensa em uma demanda descartável."""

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

pytestmark = pytest.mark.redmine_integration


@pytest.mark.skipif(
    os.getenv("GOVFLOW_RUN_SUSPENSION_HOMOLOGATION") != "1",
    reason="Homologação real requer GOVFLOW_RUN_SUSPENSION_HOMOLOGATION=1.",
)
def test_disposable_demand_resumes_to_its_origin_in_redmine() -> None:
    settings = ConfigManager().load()
    assert settings.redmine_url and settings.redmine_api_key and settings.redmine_tracker_id
    reader = RedmineReadService(
        RedmineProvider(RedmineClient(settings.redmine_url, settings.redmine_api_key))
    )
    writer = IssueWriter(settings.redmine_url, settings.redmine_api_key)
    projects, _, statuses = reader.demand_options()
    pilot = next(project for project in projects if "piloto" in project.identifier.casefold())
    analysis = next(status for status in statuses if status.name == "Em Análise")
    triage = next(status for status in statuses if status.name == "Em Triagem")
    assignee = next(
        membership.user
        for membership in reader.project_memberships(pilot.id)
        if membership.user is not None
    )
    existing_id = os.getenv("GOVFLOW_SUSPENSION_ISSUE_ID")
    if existing_id:
        issue_id = int(existing_id)
    else:
        created = writer.create(
            {
                "project_id": pilot.id,
                "tracker_id": settings.redmine_tracker_id,
                "assigned_to_id": assignee.id,
                "subject": f"[GOVFLOW-TEST] Suspensa retomada {uuid4().hex[:8]}",
                "description": "Demanda descartável para homologação da retomada de Suspensa.",
            }
        )
        issue_id = created.id
    print(f"DEMANDA_DESCARTAVEL={issue_id}")
    before = reader.issue(issue_id)
    assert before.assigned_to and before.assigned_to["id"] == assignee.id

    workflow = RedmineWorkflowService(writer, reader)
    operator = CurrentUser("Homologação GovFlow", DemoRole.ADMINISTRADOR)
    if before.status["name"] == "Suspensa":
        suspended = before
    else:
        if before.status["name"] == "Nova":
            writer.update(issue_id, {"status_id": triage.id})
            before = reader.issue(issue_id)
        if before.status["name"] == "Em Triagem":
            writer.update(issue_id, {"status_id": analysis.id})
            before = reader.issue(issue_id)
        assert before.status["name"] == "Em Análise"
        suspended = workflow.transition(
            issue_id, operator, "suspend_demand", "Pausa controlada para homologação"
        ).issue
    assert suspended.status["name"] == "Suspensa"
    assert suspended.assigned_to == before.assigned_to

    resumed = workflow.transition(
        issue_id, operator, "resume_demand", "Pausa controlada concluída"
    ).issue
    assert resumed.status["name"] == "Em Análise"
    assert resumed.assigned_to == before.assigned_to
    notes = "\n".join(str(journal.get("notes") or "") for journal in resumed.journals or [])
    assert "Motivo da suspensão: Pausa controlada para homologação" in notes
    assert "Motivo da retomada: Pausa controlada concluída" in notes
    assert "Macroetapa de retorno: Em Análise / Refinamento" in notes
