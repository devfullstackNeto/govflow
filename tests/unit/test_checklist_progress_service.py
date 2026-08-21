from types import SimpleNamespace

from app.web.services.checklist_progress_service import ChecklistProgressService


def test_checklist_is_pending_until_all_items_are_reviewed() -> None:
    fields = [
        SimpleNamespace(name="VT01 Requisitos implementados"),
        SimpleNamespace(name="VT02 Crit. aceite técnico"),
    ]
    issue_fields = [{"name": "VT01 Requisitos implementados", "value": "Conforme"}]

    result = ChecklistProgressService().build(fields, issue_fields)

    assert result[0].complete is False
    assert result[0].completed_items == 1
    assert result[0].total_items == 2


def test_checklist_accepts_not_applicable_as_humanly_reviewed() -> None:
    fields = [SimpleNamespace(name="H01 Funcionalidade conferida")]
    issue_fields = [{"name": "H01 Funcionalidade conferida", "value": "Não aplicável"}]

    result = ChecklistProgressService().build(fields, issue_fields)

    assert result[1].complete is True
