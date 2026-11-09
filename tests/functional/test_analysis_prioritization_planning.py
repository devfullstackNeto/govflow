import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.modules.redmine.application.gate_service import (
    GateEvaluation,
    GateRequirement,
    GateState,
)
from app.modules.redmine.application.models import Issue, IssuePriority, IssueStatus
from app.modules.redmine.domain.exceptions import RedmineIssueUpdateError
from app.web import main


class FlowReader:
    def __init__(self, status_id: int, status_name: str) -> None:
        self.current = Issue(
            id=88,
            subject="Demanda reutilizável",
            project={"id": 1197, "name": "Projeto PDS"},
            tracker={"id": 2, "name": "Demanda"},
            status={"id": status_id, "name": status_name},
            priority={"id": 2, "name": "Normal"},
            assigned_to={"id": 7, "name": "Analista"},
            author={"id": 8, "name": "Demandante"},
            description="Problema atual: Processo manual",
            custom_fields=[
                {"id": 10, "name": "Área Solicitante", "value": "CSTI"},
                {"id": 11, "name": "Urgência Declarada", "value": "Alta"},
                {"id": 12, "name": "Critérios de Aceite", "value": ""},
            ],
            journals=[],
            attachments=[],
        )

    def issue(self, _issue_id: int) -> Issue:
        return self.current

    def demand_options(self):
        return (
            [],
            [
                IssuePriority(id=2, name="Normal"),
                IssuePriority(id=3, name="Alta"),
            ],
            [
                IssueStatus(id=9, name="Em Análise"),
                IssueStatus(id=10, name="Priorizada"),
                IssueStatus(id=11, name="Planejada"),
            ],
        )


class FlowWriter:
    def __init__(self, reader: FlowReader) -> None:
        self.reader = reader
        self.calls: list[dict[str, object]] = []

    def update(self, _issue_id: int, changes: dict[str, object]) -> None:
        self.calls.append(changes)
        issue = self.reader.current
        if changes.get("status_id") == 10:
            issue.status = {"id": 10, "name": "Priorizada"}
        elif changes.get("status_id") == 11:
            issue.status = {"id": 11, "name": "Planejada"}
        if changes.get("priority_id") == 3:
            issue.priority = {"id": 3, "name": "Alta"}
        for changed in changes.get("custom_fields", []):
            field = next(
                item for item in issue.custom_fields or [] if item["id"] == changed["id"]
            )
            field["value"] = changed["value"]
        if changes.get("notes"):
            issue.journals = [
                *(issue.journals or []),
                {
                    "created_on": "2026-09-15T12:00:00Z",
                    "user": {"name": "Usuário de demonstração"},
                    "notes": changes["notes"],
                    "details": [],
                },
            ]


def configure(monkeypatch, status_id: int, status_name: str):
    reader = FlowReader(status_id, status_name)
    writer = FlowWriter(reader)
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "IssueWriter", lambda *_args: writer)
    monkeypatch.setattr(main, "_attach_process_document_for_completed_action", lambda *_a: None)
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                redmine_url="http://redmine",
                redmine_api_key="key",
                demo_mode=True,
                presentation_mode=False,
            )
        ),
    )
    return reader, writer


def analysis_payload() -> dict[str, str]:
    return {
        "action": "prioritize",
        "acceptance_criteria_json": json.dumps(
            [
                {"description": "Permitir consulta", "required": True},
                {"description": "Exportar relatório", "required": False},
            ]
        ),
        "record__refined_problem": "Processo manual",
        "record__refined_objective": "Automatizar consulta",
        "record__audience": "Servidores",
        "record__benefit": "Reduzir retrabalho",
        "record__justification": "Ganho operacional",
        "record__scope": "Consulta e exportação",
        "record__risk": "Médio",
        "record__wsjf_business_value": "4",
        "record__wsjf_urgency": "3",
        "record__wsjf_risk_reduction": "4",
        "record__wsjf_size": "2",
        "record__wsjf_score": "99,00",
        "record__wsjf_band": "Forjada",
        "record__recommendation": "Recomendar priorização",
        "record__recommendation_justification": "Valor institucional",
        "record__responsible": "Analista",
        "record__final_priority": "2",
        "record__priority_justification": "Decisão institucional mantém prioridade normal",
        "record__decision_responsible": "Gestor",
    }


def test_analysis_to_prioritization_persists_structured_criteria_and_server_wsjf(
    monkeypatch,
) -> None:
    reader, writer = configure(monkeypatch, 9, "Em Análise")
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")
    client.headers["Origin"] = "http://testserver"

    response = client.post("/demands/88/commands", data=analysis_payload())

    assert response.status_code == 200
    assert response.json()["status"] == "Priorizada"
    stored = next(item for item in reader.current.custom_fields or [] if item["id"] == 12)
    assert "[Obrigatório] Permitir consulta" in stored["value"]
    assert "[Opcional] Exportar relatório" in stored["value"]
    journal = str(writer.calls[0]["notes"])
    assert "**Indicador WSJF adaptado:** 5,50" in journal
    assert "**Faixa indicativa:** Alta" in journal
    assert "**Prioridade final:** Normal" in journal
    assert reader.current.priority["name"] == "Normal"
    assert writer.calls[0]["priority_id"] == 2
    assert len(writer.calls) == 1
    assert writer.calls[-1]["status_id"] == 10


def test_prioritized_to_planned_records_only_planning_authorization(monkeypatch) -> None:
    reader, writer = configure(monkeypatch, 10, "Priorizada")
    reader.current.custom_fields[2]["value"] = (
        "## Critérios de aceite estruturados — GovFlow v1\n"
        "1. [Obrigatório] Permitir consulta"
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Administrador")
    client.headers["Origin"] = "http://testserver"

    response = client.post(
        "/demands/88/commands",
        data={
            "action": "plan",
            "record__responsible": "Gestor",
            "record__team": "Equipe GovFlow",
            "record__start_date": "2026-09-16",
            "record__due_date": "2026-09-30",
            "record__release": "HOM-88",
            "record__contract": "Não aplicável",
            "record__strategy": "Execução controlada",
            "record__dependencies": "Sem impedimentos",
            "record__agile_reference": "Backlog de homologação",
            "record__acceptance_criteria": reader.current.custom_fields[2]["value"],
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Planejada"
    assert reader.current.priority["name"] == "Normal"
    assert "priority_id" not in writer.calls[0]
    assert "## Autorização do Planejamento" in str(writer.calls[0]["notes"])
    assert "**Estratégia de execução:** Execução controlada" in str(writer.calls[0]["notes"])
    assert len(writer.calls) == 1
    assert writer.calls[-1]["status_id"] == 11


def test_prioritization_rejects_priority_outside_current_redmine_catalog(monkeypatch) -> None:
    reader, writer = configure(monkeypatch, 9, "Em Análise")
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")
    client.headers["Origin"] = "http://testserver"
    payload = analysis_payload()
    payload["record__final_priority"] = "9999"

    response = client.post("/demands/88/commands", data=payload)

    assert response.status_code == 422
    assert response.json()["field_errors"] == {
        "final_priority": "A prioridade final deve corresponder ao catálogo atual do Redmine."
    }
    assert reader.current.status["name"] == "Em Análise"
    assert writer.calls == []


def test_blocked_gate_does_not_leave_an_institutional_journal(monkeypatch) -> None:
    _, writer = configure(monkeypatch, 9, "Em Análise")
    blocked = GateEvaluation(
        "G2", "Pronto para priorização",
        (GateRequirement("acceptance_criteria", GateState.FAIL, "Critério pendente."),),
    )
    monkeypatch.setattr(
        "app.modules.redmine.application.workflow_service.GateService",
        lambda: SimpleNamespace(
            for_action=lambda *_args: blocked, validate_exception=lambda *_args: False,
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.post(
        "/demands/88/commands",
        data=analysis_payload(),
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 409
    assert writer.calls == []


@pytest.mark.usefixtures("demo_portal")
def test_wsjf_endpoint_uses_the_same_server_service() -> None:
    response = TestClient(main.app).get(
        "/api/institutional-priority/wsjf",
        params={"business_value": 4, "urgency": 3, "risk_reduction": 4, "size": 2},
    )

    assert response.status_code == 200
    assert response.json()["score"] == "5,50"
    assert response.json()["recommendation"] == "Alta"


def test_redmine_refusal_does_not_write_a_separate_institutional_journal(monkeypatch):
    reader, writer = configure(monkeypatch, 9, "Em Análise")
    original = writer.update

    def reject_transition(issue_id, changes):
        if "status_id" in changes:
            raise RedmineIssueUpdateError("Redmine recusou a alteração.", 409)
        original(issue_id, changes)

    monkeypatch.setattr(writer, "update", reject_transition)
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")
    response = client.post(
        "/demands/88/commands", data=analysis_payload(), headers={"Origin": "http://testserver"}
    )
    assert response.status_code == 409
    assert writer.calls == []
    assert reader.current.status["name"] == "Em Análise"
    assert not reader.current.journals


def test_concurrent_forms_from_same_snapshot_write_only_once(monkeypatch):
    reader, writer = configure(monkeypatch, 9, "Em Análise")
    snapshot = reader.current.updated_on or ""
    barrier = Barrier(2, timeout=10)

    def submit():
        client = TestClient(main.app)
        client.cookies.set("govflow_demo_role", "Analista CSTI")
        barrier.wait()
        return client.post(
            "/demands/88/commands",
            data={
                **analysis_payload(), "expected_status": "Em Análise",
                "expected_updated_on": snapshot,
            },
            headers={"Origin": "http://testserver"},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(submit) for _ in range(2)]
        assert sorted(result.result(timeout=15) for result in results) == [200, 409]
    assert len(writer.calls) == 1
    assert reader.current.status["name"] == "Priorizada"


def test_triage_decision_requiring_complementation_cannot_advance_to_analysis(monkeypatch):
    reader, writer = configure(monkeypatch, 8, "Em Triagem")
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")
    response = client.post(
        "/demands/88/commands",
        data={
            "action": "analyze", "record__completeness": "Conforme",
            "record__clarity": "Conforme", "record__requester_identified": "Conforme",
            "record__correct_project": "Conforme", "record__demand_type": "Evolução",
            "record__requester_area": "CSTI", "record__complement": "Sim",
            "record__classification": "Demanda", "record__responsible": "Analista",
            "record__decision": "Solicitar complementação",
        },
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 422
    assert "complement" in response.json()["field_errors"]
    assert not writer.calls
    assert reader.current.status["name"] == "Em Triagem"
