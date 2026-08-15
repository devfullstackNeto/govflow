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
    assert all(step.state == "future" for step in new.steps[1:])
    assert correction.current_status == "Em Correção"
    assert correction.recognized is True


def test_workflow_handles_closed_and_unknown_statuses() -> None:
    closed = WorkflowProgressService().build(SimpleNamespace(status={"name": "Encerrada"}), [])
    unknown = WorkflowProgressService().build(SimpleNamespace(status={"name": "Externo"}), [])

    assert closed.steps[-1].state == "current"
    assert closed.steps[-1].gate == "G8"
    assert unknown.recognized is False
    assert all(step.state == "future" for step in unknown.steps)
