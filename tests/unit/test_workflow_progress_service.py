from types import SimpleNamespace

from app.web.services.workflow_progress_service import WorkflowProgressService


def test_workflow_marks_execution_and_return_event() -> None:
    issue = SimpleNamespace(
        status={"name": "Em Execução"},
        journals=[
            {
                "created_on": "2026-08-11",
                "user": {"name": "Validador"},
                "details": [
                    {
                        "property": "attr",
                        "name": "status_id",
                        "old_value": "7",
                        "new_value": "11",
                    }
                ],
            }
        ],
    )
    statuses = [
        SimpleNamespace(id=7, name="Em Validação Técnica"),
        SimpleNamespace(id=11, name="Em Correção"),
    ]

    data = WorkflowProgressService().build(issue, statuses)

    assert data.recognized is True
    assert len(data.steps) == 12
    assert next(step for step in data.steps if step.name == "Em Execução").state == "current"
    assert next(step for step in data.steps if step.name == "Em Execução").label == "Execução"
    assert data.events[0].old_status == "Em Validação Técnica"
    assert data.events[0].new_status == "Em Correção"


def test_workflow_marks_new_and_correction_statuses() -> None:
    new = WorkflowProgressService().build(SimpleNamespace(status={"name": "Nova"}), [])
    correction = WorkflowProgressService().build(
        SimpleNamespace(status={"name": "Em Correção"}),
        [],
    )

    assert new.steps[0].state == "current"
    assert new.current_stage == "Registro"
    assert new.next_action == "Realizar triagem"
    assert new.expected_owner == "Analista CSTI"
    assert all(step.state == "future" for step in new.steps[1:])
    assert correction.current_status == "Em Correção"
    assert correction.recognized is True


def test_workflow_handles_closed_and_unknown_statuses() -> None:
    closed = WorkflowProgressService().build(SimpleNamespace(status={"name": "Encerrada"}), [])
    unknown = WorkflowProgressService().build(SimpleNamespace(status={"name": "Externo"}), [])

    assert closed.steps[-1].state == "current"
    assert closed.steps[-1].gate == "G8"
    assert closed.next_action.startswith("Ciclo concluído")
    assert unknown.recognized is False
    assert all(step.state == "future" for step in unknown.steps)


def test_complement_remains_transverse_to_the_origin_macro_stage() -> None:
    progress = WorkflowProgressService().build(
        SimpleNamespace(status={"name": "Em Complementação"}),
        [],
    )

    assert progress.recognized is True
    assert progress.current_stage == "Triagem"
    assert progress.current_macro_status == "Em Triagem"
    assert progress.operational_state == "Em Complementação"
    assert progress.next_action == "Responder à solicitação de complementação"
    assert progress.expected_owner == "Demandante"
    assert len(progress.steps) == 12
    assert all(step.name != "Em Complementação" for step in progress.steps)
    assert next(step for step in progress.steps if step.name == "Em Triagem").state == "current"
    assert next(step for step in progress.steps if step.name == "Em Análise").state == "future"


def test_transverse_stage_uses_real_journal_origin_and_since_date() -> None:
    progress = WorkflowProgressService().build(
        SimpleNamespace(
            status={"name": "Em Complementação"},
            journals=[
                {
                    "created_on": "2026-09-20T14:10:00Z",
                    "user": {"name": "Analista"},
                    "details": [
                        {
                            "property": "attr",
                            "name": "status_id",
                            "old_value": "9",
                            "new_value": "16",
                        }
                    ],
                }
            ],
        ),
        [
            SimpleNamespace(id=9, name="Em Análise"),
            SimpleNamespace(id=16, name="Em Complementação"),
        ],
    )

    assert progress.current_stage == "Análise"
    assert progress.current_macro_status == "Em Análise"
    assert progress.operational_since == "2026-09-20T14:10:00Z"
    assert next(step for step in progress.steps if step.name == "Em Análise").state == "current"


def test_blocked_status_exposes_resume_owner_and_next_action() -> None:
    progress = WorkflowProgressService().build(
        SimpleNamespace(status={"name": "Bloqueada"}),
        [],
    )

    assert progress.recognized is True
    assert progress.current_stage == "Execução"
    assert progress.operational_state == "Bloqueada"
    assert progress.expected_owner == "Executor / Fábrica"
    assert progress.next_action == "Registrar resolução do impedimento e retomar execução"
