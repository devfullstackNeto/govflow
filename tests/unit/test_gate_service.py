import pytest

from app.modules.identity import CurrentUser, DemoRole
from app.modules.redmine.application.gate_service import (
    GateBlockedError,
    GateException,
    GateService,
    GateState,
)
from app.modules.redmine.application.models import Issue


def _issue(**values: object) -> Issue:
    payload = {
        "id": 18,
        "subject": "Demanda de teste",
        "project": {"name": "PDS"},
        "status": {"name": "Planejada"},
        "description": "Descrição confirmada.",
        "priority": {"name": "Alta"},
        "assigned_to": {"name": "Ana"},
        "custom_fields": [{"name": "Critérios de Aceite", "value": "Critério 1"}],
    }
    payload.update(values)
    return Issue.model_validate(payload)


def _lifecycle_journals() -> list[dict[str, object]]:
    vt = "\n".join(
        f"**VT{index:02d} - Item {index}:** Conforme" for index in range(1, 11)
    )
    return [
        {
            "notes": (
                "## Conclusão da Execução\n"
                "**Resumo do que foi executado:** Implementação concluída\n"
                "**Versão, build ou release:** 21A.1\n"
                "**Revisão técnica ou por pares:** Revisão aprovada\n"
                "**Testes básicos executados:** Testes aprovados\n"
                "**Critérios aplicáveis verificados:** Critérios atendidos\n"
                "**Evidências técnicas:** Relatório de CI"
            )
        },
        {
            "notes": (
                "## Validação Técnica\n"
                f"{vt}\n"
                "**Versão validada:** 21A.1\n"
                "**Ambiente validado:** Homologação\n"
                "**Resultado dos critérios de aceite:** Atendidos\n"
                "**Evidências e referências:** Relatório VT\n"
                "**Decisão:** Aprovar validação"
            )
        },
        {"notes": "## Homologação Funcional\n**Resultado:** Homologada"},
        {
            "notes": (
                "## Registro de Implantação e Monitoramento\n"
                "**Plano de implantação:** Plano aprovado\n"
                "**Plano de rollback:** Rollback testado\n"
                "**Verificação de segurança:** Conforme\n"
                "**Preparação da operação:** Equipe orientada\n"
                "**Versão implantada:** 21A.1\n"
                "**Resultado da implantação:** Implantada com sucesso\n"
                "**Evidências da implantação:** Log de implantação\n"
                "**Monitoramento inicial:** Estável"
            )
        },
        {
            "notes": (
                "## Preparação do Recebimento\n"
                "**Aceite da entrega:** Aceita\n"
                "**Medição realizada:** Medição 21A\n"
                "**Verificação de SLA:** Atendido\n"
                "**Parecer de recebimento:** Favorável\n"
                "**Documentação conferida:** Completa\n"
                "**Evidências de recebimento:** Termo assinado"
            )
        },
        {
            "notes": (
                "## Encerramento Institucional\n"
                "**Documentação final:** Repositório atualizado\n"
                "**Pendências remanescentes:** Nenhuma\n"
                "**Transição para operação ou sustentação:** Concluída\n"
                "**Lições aprendidas:** Registro consolidado\n"
                "**Evidências de encerramento:** Ata final"
            )
        },
    ]


def test_gate_passes_when_all_real_requirements_are_present() -> None:
    service = GateService(
        {"G3": {"name": "Pronta", "requirements": ["assignee", "acceptance_criteria"]}}
    )

    evaluation = service.evaluate("G3", _issue())

    assert evaluation.passed
    assert {item.state for item in evaluation.requirements} == {GateState.PASS}


def test_gate_fails_for_empty_real_field_and_is_unknown_without_source() -> None:
    service = GateService(
        {"G3": {"name": "Pronta", "requirements": ["assignee", "acceptance_criteria"]}}
    )

    failed = service.evaluate("G3", _issue(assigned_to=None))
    unknown = service.evaluate("G3", _issue(custom_fields=[]))

    assert not failed.passed
    assert failed.requirements[0].state == GateState.FAIL
    assert unknown.requirements[1].state == GateState.UNKNOWN


def test_gate_exception_requires_governance_and_complete_information() -> None:
    service = GateService({"G3": {"name": "Pronta", "requirements": ["assignee"]}})
    evaluation = service.evaluate("G3", _issue(assigned_to=None))
    exception = GateException(
        gate="G3",
        reason="Risco aceito",
        risk="Médio",
        impact="Controlado",
        compensating_control="Revisão posterior",
        responsible="CSTI",
        approver="Governança",
        regularization_due_date="2026-09-01",
        evidence="Ata de decisão",
    )

    assert service.validate_exception(
        evaluation,
        exception,
        CurrentUser("Gov", DemoRole.GOVERNANCA),
    )
    with pytest.raises(PermissionError):
        service.validate_exception(evaluation, exception, CurrentUser("Ana", DemoRole.ANALISTA))
    with pytest.raises(GateBlockedError):
        raise GateBlockedError(evaluation)


def test_post_deployment_gates_use_structured_journals() -> None:
    service = GateService(
        {
            "G7": {"name": "Recebimento", "requirements": ["receipt_evidence"]},
            "G8": {"name": "Encerramento", "requirements": ["closing_evidence"]},
        }
    )
    issue = _issue(journals=_lifecycle_journals())

    assert service.evaluate("G7", issue).passed
    assert service.evaluate("G8", issue).passed


def test_g6_guards_deployment_not_homologation_decision() -> None:
    service = GateService()
    issue = _issue(custom_fields=[])

    assert service.for_action("homologate", issue) is None
    evaluation = service.for_action("deploy", issue)
    assert evaluation is not None
    assert evaluation.gate == "G6"
    assert not evaluation.passed


def test_all_institutional_gates_have_pass_and_fail_scenarios() -> None:
    service = GateService()
    complete = _issue(
        journals=_lifecycle_journals(),
        custom_fields=[
            {"name": "Área Solicitante", "value": "CSTI"},
            {"name": "Urgência Declarada", "value": "Alta"},
            {"name": "Critérios de Aceite", "value": "Critério 1"},
        ],
    )
    incomplete = _issue(
        subject="",
        description=None,
        priority=None,
        assigned_to=None,
        journals=[],
        custom_fields=[],
    )

    for gate in ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"):
        assert service.evaluate(gate, complete).passed, gate
        assert not service.evaluate(gate, incomplete).passed, gate
