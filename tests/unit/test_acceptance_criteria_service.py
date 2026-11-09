import json

import pytest

from app.web.services.acceptance_criteria_service import (
    AcceptanceCriteriaService,
    AcceptanceCriteriaValidationError,
)


def test_structured_criteria_round_trip_preserves_order_and_requirement() -> None:
    service = AcceptanceCriteriaService()
    criteria = service.from_json(
        json.dumps(
            [
                {"description": "Permitir consulta", "required": True},
                {"description": "Exportar relatório", "required": False},
            ]
        )
    )

    stored = service.serialize(criteria)
    restored = service.parse(stored)

    assert [item.description for item in restored] == [
        "Permitir consulta",
        "Exportar relatório",
    ]
    assert [item.required for item in restored] == [True, False]
    assert [item.order for item in restored] == [1, 2]


def test_legacy_text_remains_readable_as_required_criteria() -> None:
    criteria = AcceptanceCriteriaService().parse("- Consultar dados\n2. Emitir comprovante")

    assert [item.description for item in criteria] == [
        "Consultar dados",
        "Emitir comprovante",
    ]
    assert all(item.required for item in criteria)


def test_empty_structured_criterion_is_rejected() -> None:
    with pytest.raises(AcceptanceCriteriaValidationError):
        AcceptanceCriteriaService().from_json('[{"description":"","required":true}]')

