from app.modules.redmine.application.gate_service import GateService
from app.modules.redmine.application.models import Issue
from app.web.services.demand_traceability_service import DemandTraceabilityService
from app.web.services.workflow_progress_service import WorkflowProgressService


def test_traceability_uses_explicit_redmine_links_and_gate_service():
    issue = Issue.model_validate(
        {
            "id": 42,
            "subject": "Acesso",
            "project": {"id": 1, "name": "PDS"},
            "status": {"id": 6, "name": "Em Execução"},
            "author": {"name": "Ana"},
            "assigned_to": {"name": "Beto"},
            "description": "Solicitação de acesso",
            "fixed_version": {"id": 3, "name": "v2"},
            "parent": {"id": 41},
            "custom_fields": [
                {
                    "name": "Critérios de Aceite",
                    "value": "1. [Obrigatório] Login autorizado\n2. [Opcional] Atalho",
                }
            ],
            "relations": [{"issue_id": 42, "issue_to_id": 43, "relation_type": "relates"}],
            "attachments": [
                {
                    "id": 1,
                    "filename": "login.pdf",
                    "description": "GovFlow Evidence | origin=Etapa Em Execução; Login autorizado",
                },
                {"id": 2, "filename": "avulso.pdf"},
                {
                    "id": 3,
                    "filename": "monitoramento.txt",
                    "description": "GovFlow Evidence | origin=Etapa Implantada",
                },
            ],
            "journals": [
                {
                    "notes": (
                        "## Conclusão da Execução\n"
                        "**Versão, build ou release:** v2\n"
                        "**Critérios aplicáveis verificados:** Login autorizado"
                    ),
                    "user": {"name": "Beto"},
                    "created_on": "2026-10-15",
                },
                {
                    "notes": (
                        "## Análise e Refinamento\n"
                        "**Problema refinado:** Acesso controlado\n"
                        "**Indicador WSJF adaptado:** 5,50\n"
                        "**Recomendação da análise:** Recomendar priorização\n"
                        "**Prioridade final:** Normal\n"
                        "**Responsável pela decisão de prioridade:** Gestor"
                    ),
                    "user": {"name": "Ana"},
                    "created_on": "2026-10-14",
                },
                {"notes": "## Validação Técnica\n**Ambiente validado:** Homologação"},
            ],
        }
    )
    workflow = WorkflowProgressService().build(issue, [])
    trace = DemandTraceabilityService().build(issue, workflow)
    execution = next(stage for stage in trace.stages if stage["key"] == "Execução")
    analysis = next(stage for stage in trace.stages if stage["key"] == "Análise")
    prioritization = next(stage for stage in trace.stages if stage["key"] == "Priorização")
    homologation = next(stage for stage in trace.stages if stage["key"] == "Homologação")
    production = next(stage for stage in trace.stages if stage["key"] == "Produção / Monitoramento")
    assert [stage["title"] for stage in trace.stages] == [
        "Registro", "Triagem", "Análise", "Priorização", "Planejamento", "Execução",
        "Validação Técnica", "Homologação", "Implantação",
        "Produção / Monitoramento", "Recebimento", "Encerramento",
    ]
    assert len(analysis["journals"]) == 1
    assert not prioritization["journals"]
    assert prioritization["priority_decisions"][0]["values"] == (
        ("Indicador WSJF adaptado", "5,50"),
        ("Recomendação da análise", "Recomendar priorização"),
        ("Prioridade final", "Normal"),
        ("Responsável pela decisão de prioridade", "Gestor"),
    )
    assert execution["evidence"][0].filename == "login.pdf"
    assert [item.filename for item in production["evidence"]] == ["monitoramento.txt"]
    assert execution["journals"][0]["version"] == "v2"
    assert not homologation["journals"]  # Menção no valor não é journal de homologação.
    assert trace.criteria[0]["mentions"][0]["stage"] == "Execução"
    assert trace.criteria[0]["evidence"][0].filename == "login.pdf"
    assert not trace.criteria[1]["evidence"]
    assert trace.unassigned_evidence[0].filename == "avulso.pdf"
    assert len(trace.unassigned_evidence) == 1
    assert trace.version == "v2" and trace.parent_id == 41
    assert trace.relations == ({"id": 43, "type": "relates"},)
    assert trace.gates[2]["state"] == (
        "Atendido" if GateService().evaluate("G3", issue).passed else "Bloqueado"
    )
    assert not any("Atalho" in item for item in trace.inconsistencies)
