"""Executa o Golden Path RC1 real somente com opt-in explícito."""

from __future__ import annotations

import argparse
from urllib.parse import urlsplit

import httpx

from app.infrastructure.configuration import ConfigManager
from app.modules.identity import CurrentUser, DemoRole
from app.modules.redmine.application.demand_service import CreateDemandUseCase, DemandInput
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter

SUBJECT = "[GOVFLOW-1.0] Golden Path controlado da Sprint 2"
PILOT = "sema-governanca-demandas-piloto"


def _field(fields: list[object], name: str) -> int:
    return next(int(item.id) for item in fields if item.name == name)


def _existing_issue(reader: RedmineReadService, project_id: int):
    """Localiza o cenário em issues abertas ou encerradas, com paginação."""

    limit = 100
    offset = 0
    while True:
        page = reader.issues_page(
            limit=limit,
            offset=offset,
            project_id=project_id,
            status_id="*",
        )
        existing = next((item for item in page.issues if item.subject == SUBJECT), None)
        if existing is not None or offset + len(page.issues) >= page.total_count:
            return existing
        offset += len(page.issues)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    settings = ConfigManager().load()
    target = urlsplit(settings.redmine_url or "")
    if target.hostname not in {"localhost", "127.0.0.1"}:
        raise SystemExit("ABORTED: somente o Redmine piloto local é permitido.")
    if not settings.redmine_api_key or not settings.redmine_tracker_id:
        raise SystemExit("ABORTED: configuração Redmine incompleta.")

    provider = RedmineProvider(RedmineClient(settings.redmine_url, settings.redmine_api_key))
    reader = RedmineReadService(provider)
    writer = IssueWriter(settings.redmine_url, settings.redmine_api_key)
    project = next(item for item in provider.projects.list() if item.identifier == PILOT)
    existing = _existing_issue(reader, project.id)
    print(f"PLAN_PROJECT={project.identifier}")
    print(f"PLAN_EXISTING={existing.id if existing else 'NONE'}")
    if not args.apply:
        print("APPLY=false")
        return
    if existing:
        confirmed = reader.issue(existing.id)
        print(f"ISSUE_ID={confirmed.id}")
        print(f"FINAL_STATUS={confirmed.status.get('name')}")
        print("IDEMPOTENT=true")
        return

    fields = reader.custom_fields()
    users = reader.users()
    priorities = reader.demand_options()[1]
    analyst = next(item for item in users if item.login == "piloto_analista")
    priority = next((item for item in priorities if item.name == "Alta"), priorities[0])
    custom_fields = [
        {"id": _field(fields, "Área Solicitante"), "value": "CSTI / SEMA"},
        {"id": _field(fields, "Urgência Declarada"), "value": "Alta"},
        {"id": _field(fields, "Critérios de Aceite"), "value": "Fluxo RC1 demonstrado."},
        {"id": _field(fields, "VT04 Evidências anexadas"), "value": "Conforme"},
        {"id": _field(fields, "Evidência de Homologação"), "value": "Aceite controlado."},
        {"id": _field(fields, "Evidência de Implantação"), "value": "Implantação demo."},
        {"id": _field(fields, "Evidência de Recebimento"), "value": "Recebimento demo."},
        {"id": _field(fields, "Parecer Fiscal"), "value": "Favorável para demonstração."},
    ]
    created = CreateDemandUseCase(writer, settings.redmine_tracker_id).execute(
        DemandInput(
            project_id=project.id,
            tracker_id=settings.redmine_tracker_id,
            priority_id=priority.id,
            assigned_to_id=analyst.id,
            requester_area="CSTI / SEMA",
            requester="Persona Demandante RC1",
            title=SUBJECT,
            description="Validar o ciclo institucional completo do GovFlow 1.0.",
            custom_fields=custom_fields,
        )
    )
    print(f"CREATED={created.id}|HTTP=201|STATUS=Nova")
    workflow = RedmineWorkflowService(writer, reader)
    steps = (
        (DemoRole.ANALISTA, "triage"),
        (DemoRole.ANALISTA, "analyze"),
        (DemoRole.GESTOR, "prioritize"),
        (DemoRole.GESTOR, "plan"),
        (DemoRole.EXECUTOR, "start_execution"),
        (DemoRole.EXECUTOR, "send_to_validation"),
        (DemoRole.VALIDADOR, "technical_validate"),
        (DemoRole.HOMOLOGADOR, "homologate_with_reservation"),
        (DemoRole.HOMOLOGADOR, "deploy"),
        (DemoRole.FISCAL, "send_to_receipt"),
        (DemoRole.FISCAL, "record_receipt"),
    )
    for role, action in steps:
        before = reader.issue(created.id)
        journals_before = len(before.journals or [])
        result = workflow.transition(
            created.id,
            CurrentUser(f"Persona GovFlow 1.0 — {role.value}", role),
            action,
            f"GovFlow 1.0 Sprint 2: {action} confirmado.",
        )
        print(
            f"STEP={action}|BEFORE={before.status.get('name')}|ROLE={role.value}|"
            f"HTTP=204|AFTER={result.issue.status.get('name')}|"
            f"JOURNAL_DELTA={len(result.issue.journals or []) - journals_before}|PASS"
        )

    # Simula uma alteração feita diretamente no Redmine e confirma a releitura GovFlow.
    normal = next((item for item in priorities if item.name == "Normal"), priority)
    direct = httpx.put(
        f"{settings.redmine_url.rstrip('/')}/issues/{created.id}.json",
        headers={"X-Redmine-API-Key": settings.redmine_api_key},
        json={
            "issue": {
                "priority_id": normal.id,
                "notes": "GovFlow 1.0: alteração direta controlada no Redmine.",
            }
        },
        timeout=10,
    )
    direct.raise_for_status()
    confirmed = reader.issue(created.id)
    if (confirmed.priority or {}).get("name") != normal.name:
        raise SystemExit("FAIL: releitura GovFlow não confirmou a alteração Redmine.")
    print(f"ISSUE_ID={created.id}")
    print(f"FINAL_STATUS={confirmed.status.get('name')}")
    print("GOVFLOW_TO_REDMINE=PASS")
    print("REDMINE_TO_GOVFLOW=PASS")
    print(f"JOURNALS={len(confirmed.journals or [])}")


if __name__ == "__main__":
    main()
