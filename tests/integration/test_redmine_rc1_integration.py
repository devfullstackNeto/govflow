"""Validação opt-in do caminho real; exige configuração explícita do operador."""

import os

import pytest

from app.infrastructure.configuration import ConfigManager
from app.modules.redmine.application.demand_service import CreateDemandUseCase, DemandInput
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter

pytestmark = pytest.mark.redmine_integration


@pytest.mark.skipif(
    os.getenv("GOVFLOW_RUN_REDMINE_INTEGRATION") != "1",
    reason="Defina GOVFLOW_RUN_REDMINE_INTEGRATION=1 para escrever uma issue [RC1-TEST].",
)
def test_real_redmine_create_update_and_reread() -> None:
    settings = ConfigManager().load()
    assert settings.redmine_url and settings.redmine_api_key and settings.redmine_tracker_id
    writer = IssueWriter(settings.redmine_url, settings.redmine_api_key)
    reader = RedmineReadService(
        RedmineProvider(RedmineClient(settings.redmine_url, settings.redmine_api_key))
    )
    projects = reader.demand_options()[0]
    pilot_project = next(project for project in projects if "piloto" in project.identifier)
    issue = CreateDemandUseCase(writer, settings.redmine_tracker_id).execute(
        DemandInput(
            project_id=pilot_project.id,
            tracker_id=settings.redmine_tracker_id,
            title="[RC1-TEST] Integração controlada",
            description="Validação opt-in do GovFlow RC1.",
            requester_area="CSTI",
            requester="Validação RC1",
        )
    )
    writer.update(issue.id, {"notes": "[GovFlow RC1] Evidência de integração."})
    confirmed = reader.issue(issue.id)

    assert confirmed.id == issue.id
    assert confirmed.subject.startswith("[RC1-TEST]")
    assert confirmed.journals is not None
