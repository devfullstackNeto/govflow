from pathlib import Path

import pytest

from app.web.services.institutional_form_service import (
    InstitutionalFormService,
    InstitutionalFormValidationError,
)


def test_forms_are_loaded_declaratively_for_every_demonstrated_stage() -> None:
    forms = InstitutionalFormService().forms()

    assert {
        "triage",
        "analyze",
        "prioritize",
        "plan",
        "start_execution",
        "send_to_validation",
        "technical_validate",
        "homologate",
        "reject_to_correction",
        "resume_execution",
        "deploy",
        "send_to_receipt",
        "record_receipt",
    }.issubset(forms)
    assert len(forms["technical_validate"].fields) >= 10
    assert len(forms["homologate"].fields) >= 6


def test_record_validates_required_fields_without_writing() -> None:
    with pytest.raises(InstitutionalFormValidationError) as captured:
        InstitutionalFormService().record("analyze", {}, [], "Analista")

    assert "completeness" in captured.value.errors
    assert "responsible" in captured.value.errors


def test_record_maps_known_custom_fields_and_keeps_a_readable_journal() -> None:
    service = InstitutionalFormService()
    form = service.forms()["analyze"]
    values = {
        field.key: (field.options[0] if field.options else f"Valor de {field.label}")
        for field in form.fields
        if field.required
    }
    fields = [{"id": 81, "name": "Área Solicitante", "value": ""}]

    record = service.record("analyze", values, fields, "Analista CSTI")

    assert record is not None
    assert record.document == "triage-record"
    assert record.custom_fields == [{"id": 81, "value": values["requester_area"]}]
    assert "## Formulário de Triagem" in record.notes
    assert "Responsável pelo registro: Analista CSTI" in record.notes


def test_homologation_with_reservation_requires_reservation_text() -> None:
    service = InstitutionalFormService()
    form = service.forms()["homologate_with_reservation"]
    values = {
        field.key: (field.options[0] if field.options else "Informado")
        for field in form.fields
        if field.required and field.key != "reservations"
    }

    with pytest.raises(InstitutionalFormValidationError) as captured:
        service.record("homologate_with_reservation", values, [], "Homologador")

    assert captured.value.errors["reservations"]


def test_choice_values_and_decision_must_match_the_selected_action() -> None:
    service = InstitutionalFormService()
    form = service.forms()["homologate"]
    values = {
        field.key: (field.options[0] if field.options else "Informado")
        for field in form.fields
        if field.required
    }
    values["decision"] = "Homologada com ressalvas"
    values["H01"] = "Valor inexistente"

    with pytest.raises(InstitutionalFormValidationError) as captured:
        service.record("homologate", values, [], "Homologador")

    assert "H01" in captured.value.errors
    assert "decision" in captured.value.errors


def test_invalid_root_produces_no_forms(tmp_path: Path) -> None:
    path = tmp_path / "forms.yaml"
    path.write_text("spec: {}\n", encoding="utf-8")

    assert InstitutionalFormService(path).forms() == {}


def test_prefill_reuses_custom_fields_and_previous_institutional_journal() -> None:
    issue = {
        "custom_fields": [
            {"name": "Critérios de Aceite", "value": "1. [Obrigatório] Consultar"}
        ],
        "journals": [
            {
                "notes": (
                    "## Análise e Refinamento\n"
                    "**Benefício:** Evitar retrabalho\n"
                    "**Risco e criticidade:** Médio"
                )
            }
        ],
    }

    prefill = InstitutionalFormService().prefill("prioritize", issue)

    assert prefill["benefit"] == "Evitar retrabalho"
    assert prefill["risk"] == "Médio"
    assert prefill["acceptance_criteria"] == "1. [Obrigatório] Consultar"
