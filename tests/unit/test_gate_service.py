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
