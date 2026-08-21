from types import SimpleNamespace

from app.web.services.demand_validation_service import DemandValidationService


def test_validation_accepts_valid_references_and_optional_values() -> None:
    result = DemandValidationService().validate(
        1, 2, 3, None, "2026-12-31", [{"id": 1}], [SimpleNamespace(id=2)], [{"id": 3}], []
    )
    assert result.valid
    assert result.errors == {}


def test_validation_reports_multiple_invalid_references_and_date() -> None:
    result = DemandValidationService().validate(9, 8, 7, 6, "2026-02-30", [], [], [], [])
    assert not result.valid
    assert set(result.errors) == {
        "project_id",
        "tracker_id",
        "priority_id",
        "assigned_to_id",
        "due_date",
    }


def test_validation_allows_empty_date_and_rejects_invalid_format() -> None:
    service = DemandValidationService()
    valid = service.validate(1, 2, 3, None, "", [{"id": 1}], [{"id": 2}], [{"id": 3}], [])
    invalid = service.validate(
        1, 2, 3, None, "31/12/2026", [{"id": 1}], [{"id": 2}], [{"id": 3}], []
    )
    assert valid.valid
    assert invalid.errors["due_date"] == "Data prevista deve estar no formato YYYY-MM-DD."
