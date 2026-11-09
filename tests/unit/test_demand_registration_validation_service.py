from types import SimpleNamespace

from app.web.services.demand_registration_validation_service import (
    DemandRegistrationValidationService,
)


def test_specific_text_is_valid() -> None:
    result = DemandRegistrationValidationService().validate_text(
        title="Acompanhar licenças pendentes",
        description="A equipe consolida planilhas e encontra divergências diariamente.",
        objective="Reduzir o tempo necessário para identificar pendências.",
        benefit="Mais confiabilidade para a gestão.",
    )

    assert result.valid is True
    assert result.errors == {}


def test_generic_text_returns_friendly_field_errors() -> None:
    result = DemandRegistrationValidationService().validate_text(
        title="teste",
        description="asdf",
        objective="melhoria",
        benefit="n/a",
    )

    assert result.valid is False
    assert set(result.errors) == {
        "title",
        "description",
        "objetivo",
        "beneficio_esperado",
    }


def test_demand_tracker_is_required_without_silent_fallback() -> None:
    service = DemandRegistrationValidationService()
    trackers = [SimpleNamespace(id=8, name="Tarefa")]

    unavailable = service.validate_demand_tracker(tracker_id=8, trackers=trackers)

    assert unavailable.valid is False
    assert "PDS 2.0" in unavailable.errors["tracker_id"]


def test_selected_tracker_must_be_demand() -> None:
    service = DemandRegistrationValidationService()
    trackers = [
        SimpleNamespace(id=8, name="Tarefa"),
        SimpleNamespace(id=9, name="Demanda"),
    ]

    wrong = service.validate_demand_tracker(tracker_id=8, trackers=trackers)
    defaulted = service.validate_demand_tracker(tracker_id=None, trackers=trackers)

    assert wrong.valid is False
    assert defaulted.valid is True
