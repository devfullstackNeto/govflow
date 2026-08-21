"""Mapeamento puro de campos personalizados do Redmine por nome exato normalizado."""

from dataclasses import dataclass
from typing import Any
from unicodedata import combining, normalize


@dataclass(frozen=True)
class CustomFieldMapping:
    name: str
    value: str | None


@dataclass(frozen=True)
class CustomFieldResolution:
    custom_fields: list[dict[str, object]]
    found_names: set[str]
    missing_names: set[str]


class CustomFieldMappingService:
    """Resolve somente formatos simples e deixa formatos não suportados no fallback."""

    SUPPORTED_NAMES = {
        "Área Solicitante",
        "Solicitante",
        "Sistema",
        "Objetivo",
        "Benefício Esperado",
        "Urgência Declarada",
    }
    SUPPORTED_FORMATS = {"string", "text", "list"}

    def resolve(
        self,
        fields: list[Any],
        mappings: list[CustomFieldMapping],
    ) -> CustomFieldResolution:
        available = {
            self._normalized(self._value(field, "name")): field
            for field in fields
            if self._compatible(field)
        }
        payload: list[dict[str, object]] = []
        found: set[str] = set()
        missing: set[str] = set()
        for mapping in mappings:
            field = available.get(self._normalized(mapping.name))
            if not mapping.value or field is None or mapping.name not in self.SUPPORTED_NAMES:
                missing.add(mapping.name)
                continue
            if self._value(field, "field_format") == "list" and not self._list_value_allowed(
                field, mapping.value
            ):
                missing.add(mapping.name)
                continue
            identifier = self._value(field, "id")
            if not isinstance(identifier, int):
                missing.add(mapping.name)
                continue
            payload.append({"id": identifier, "value": mapping.value})
            found.add(mapping.name)
        return CustomFieldResolution(payload, found, missing)

    @staticmethod
    def _value(field: Any, name: str) -> Any:
        return field.get(name) if isinstance(field, dict) else getattr(field, name, None)

    def _compatible(self, field: Any) -> bool:
        field_type = self._value(field, "customized_type")
        field_format = self._value(field, "field_format")
        return (
            field_type in {None, "issue", "issues"}
            and self._value(field, "visible") is not False
            and field_format in self.SUPPORTED_FORMATS
        )

    def _list_value_allowed(self, field: Any, value: str) -> bool:
        options = self._value(field, "possible_values")
        return not options or value in options

    @staticmethod
    def _normalized(value: object) -> str:
        text = normalize("NFKD", str(value or ""))
        without_accents = "".join(character for character in text if not combining(character))
        return " ".join(without_accents.split()).casefold()
