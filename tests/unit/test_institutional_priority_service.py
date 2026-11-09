import pytest

from app.web.services.institutional_priority_service import (
    InstitutionalPriorityService,
    InstitutionalPriorityValidationError,
)


def test_wsjf_uses_institutional_formula_and_band() -> None:
    result = InstitutionalPriorityService().calculate(4, 3, 4, 2)

    assert result.formatted_score == "5,50"
    assert result.recommendation == "Alta"


def test_server_normalizes_client_supplied_score() -> None:
    values = {
        "wsjf_business_value": "5",
        "wsjf_urgency": "5",
        "wsjf_risk_reduction": "5",
        "wsjf_size": "5",
        "wsjf_score": "99,99",
        "wsjf_band": "Inventada",
    }

    InstitutionalPriorityService().normalize_record(values)

    assert values["wsjf_score"] == "3,00"
    assert values["wsjf_band"] == "Média"


def test_wsjf_rejects_values_outside_the_institutional_scale() -> None:
    with pytest.raises(InstitutionalPriorityValidationError):
        InstitutionalPriorityService().calculate(6, 3, 2, 1)

