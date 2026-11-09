"""Homologação opt-in das notificações em demanda descartável no Redmine real."""

import os
from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.infrastructure.configuration import ConfigManager
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter
from app.web.services.notification_service import NotificationService

pytestmark = pytest.mark.redmine_integration


@pytest.mark.skipif(
    os.getenv("GOVFLOW_RUN_NOTIFICATIONS_HOMOLOGATION") != "1",
    reason="Escrita em demanda descartável exige opt-in.",
)
def test_real_redmine_journals_drive_notifications(tmp_path):
    settings = ConfigManager().load()
    assert settings.redmine_url and settings.redmine_api_key and settings.redmine_tracker_id
    reader = RedmineReadService(
        RedmineProvider(RedmineClient(settings.redmine_url, settings.redmine_api_key))
    )
    admin = IssueWriter(settings.redmine_url, settings.redmine_api_key)
    demandante = IssueWriter(
        settings.redmine_url, settings.redmine_api_key, acting_login="piloto_demandante"
    )
    statuses = {status.name: status.id for status in reader.statuses()}
    project = next(
        project for project in reader.projects() if "piloto" in project.identifier.casefold()
    )
    members = {
        role.name: membership.user.id
        for membership in reader.project_memberships(project.id)
        if membership.user is not None
        for role in membership.roles
    }
    analyst = members["Analista Técnico"]
    executor = members["Executor e Fábrica"]
    validator = members["Validador Técnico"]
    homologator = members["Homologador"]
    requester = members["Demandante"]
    existing = os.getenv("GOVFLOW_NOTIFICATIONS_ISSUE_ID")
    if existing:
        issue_id = int(existing)
    else:
        created = demandante.create(
            {
                "project_id": project.id,
                "tracker_id": settings.redmine_tracker_id,
                "subject": f"[GOVFLOW-TEST] Notificações 23D {uuid4().hex[:8]}",
                "description": "Demanda descartável para homologação de journals e destinatários.",
                "assigned_to_id": analyst,
                "start_date": (date.today() - timedelta(days=2)).isoformat(),
                "due_date": (date.today() - timedelta(days=1)).isoformat(),
            }
        )
        issue_id = created.id
    assert issue_id != 17007
    print(f"DEMANDA_DESCARTAVEL_NOTIFICACOES={issue_id}")
    service = NotificationService(tmp_path / "notifications.sqlite3")

    def transition(status: str, assignee: int, *, writer=admin):
        writer.update(issue_id, {"status_id": statuses[status], "assigned_to_id": assignee})
        confirmed = reader.issue(issue_id)
        assert confirmed.status["name"] == status
        assert confirmed.assigned_to["id"] == assignee
        service.sync_issue(reader, confirmed, demo=False)
        return confirmed

    def recipients(kind: str, *, active_only: bool = True) -> set[str]:
        return {
            item.recipient_key
            for item in service.store.list_for(f"user:{requester}")
            if item.kind == kind and item.issue_id == issue_id and (item.active or not active_only)
        } | {
            item.recipient_key
            for user_id in (analyst, executor, validator, homologator)
            for item in service.store.list_for(f"user:{user_id}")
            if item.kind == kind and item.issue_id == issue_id and (item.active or not active_only)
        }

    created_issue = reader.issue(issue_id)
    assert created_issue.author["id"] == requester
    service.sync_issue(reader, created_issue, demo=False)
    if created_issue.status["name"] == "Nova":
        transition("Em Triagem", analyst)
        transition("Em Análise", analyst)
        transition("Em Complementação", analyst)
        assert recipients("complement_requested") == {f"user:{requester}"}
        demandante.update(
            issue_id, {"notes": "Complementação respondida pelo demandante de teste."}
        )
        assert any(
            journal.get("user", {}).get("id") == requester
            and "Complementação respondida" in str(journal.get("notes") or "")
            for journal in reader.issue(issue_id).journals or []
        )
        service.sync_issue(reader, reader.issue(issue_id), demo=False)
        assert recipients("complement_answered") == {f"user:{analyst}"}
        transition("Em Triagem", analyst)
        assert f"user:{analyst}" in recipients("complement_answered", active_only=False)
        transition("Em Análise", analyst)
        transition("Priorizada", analyst)
        transition("Planejada", executor)
        transition("Em Execução", executor)
    elif created_issue.status["name"] == "Em Homologação":
        expected = {
            "complement_requested": requester,
            "complement_answered": analyst,
            "blocked": executor,
            "resumed": executor,
            "validation_pending": validator,
            "homologation_pending": homologator,
        }
        for kind, user_id in expected.items():
            assert f"user:{user_id}" in recipients(kind, active_only=False)
        return
    else:
        assert created_issue.status["name"] == "Em Execução"
        admin.update(issue_id, {"assigned_to_id": executor})
        service.sync_issue(reader, reader.issue(issue_id), demo=False)
        assert f"user:{requester}" in recipients("complement_requested", active_only=False)
        assert f"user:{analyst}" in recipients("complement_answered", active_only=False)
    assert recipients("overdue") == {f"user:{executor}"}
    transition("Bloqueada", executor)
    assert f"user:{executor}" in recipients("blocked")
    transition("Em Execução", executor)
    assert recipients("resumed") == {f"user:{executor}"}
    transition("Em Validação Técnica", validator)
    assert recipients("validation_pending") == {f"user:{validator}"}
    transition("Em Homologação", homologator)
    assert recipients("homologation_pending") == {f"user:{homologator}"}
