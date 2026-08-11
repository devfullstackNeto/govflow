from types import SimpleNamespace

from app.web.services.custom_field_mapping_service import (
    CustomFieldMapping,
    CustomFieldMappingService,
)


def test_resolves_names_without_fixed_identifiers_or_mutation() -> None:
    fields = [
        SimpleNamespace(
            id=51,
            name="ÁREA   SOLICITANTE",
            customized_type="issue",
            field_format="string",
            visible=True,
        )
    ]
    result = CustomFieldMappingService().resolve(
        fields,
        [CustomFieldMapping("Área Solicitante", "TI")],
    )

    assert result.custom_fields == [{"id": 51, "value": "TI"}]
    assert result.found_names == {"Área Solicitante"}
    assert fields[0].name == "ÁREA   SOLICITANTE"


def test_uses_fallback_for_empty_invalid_list_and_incompatible_fields() -> None:
    fields = [
        {
            "id": 1,
            "name": "Sistema",
            "customized_type": "issue",
            "field_format": "list",
            "possible_values": ["Portal"],
        },
        {"id": 2, "name": "Objetivo", "customized_type": "issue", "field_format": "user"},
    ]
    result = CustomFieldMappingService().resolve(
        fields,
        [
            CustomFieldMapping("Sistema", "Outro"),
            CustomFieldMapping("Objetivo", "Melhorar"),
            CustomFieldMapping("Solicitante", ""),
        ],
    )

    assert result.custom_fields == []
    assert result.missing_names == {"Sistema", "Objetivo", "Solicitante"}


def test_accepts_allowed_list_value() -> None:
    result = CustomFieldMappingService().resolve(
        [
            {
                "id": 8,
                "name": "Urgência Declarada",
                "customized_type": "issue",
                "field_format": "list",
                "possible_values": ["Normal", "Alta"],
            }
        ],
        [CustomFieldMapping("Urgência Declarada", "Alta")],
    )

    assert result.custom_fields == [{"id": 8, "value": "Alta"}]
