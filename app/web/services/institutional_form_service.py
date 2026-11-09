"""Formulários declarativos das decisões do ciclo institucional."""

import re
from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file


@dataclass(frozen=True)
class InstitutionalField:
    key: str
    label: str
    field_type: str
    required: bool
    options: tuple[str, ...]
    custom_field: str | None


@dataclass(frozen=True)
class InstitutionalForm:
    action: str
    title: str
    document: str | None
    fields: tuple[InstitutionalField, ...]


@dataclass(frozen=True)
class InstitutionalRecord:
    notes: str
    custom_fields: list[dict[str, object]]
    document: str | None


class InstitutionalFormValidationError(ValueError):
    def __init__(self, errors: dict[str, str]) -> None:
        super().__init__("Revise os campos obrigatórios da decisão institucional.")
        self.errors = errors


class InstitutionalFormService:
    """Valida dados de formulário e os converte em journal/campos Redmine."""

    def __init__(self, path: Path = Path("configs/sema/process_forms.yaml")) -> None:
        self._forms = self._load(path)

    def forms(self) -> dict[str, InstitutionalForm]:
        return self._forms.copy()

    def record(
        self,
        action: str,
        values: dict[str, str],
        issue_fields: list[object],
        actor: str,
    ) -> InstitutionalRecord | None:
        form = self._forms.get(action)
        if form is None:
            return None
        normalized = {key: value.strip() for key, value in values.items()}
        errors = {
            field.key: f"{field.label} é obrigatório."
            for field in form.fields
            if field.required and not normalized.get(field.key)
        }
        for field in form.fields:
            value = normalized.get(field.key)
            if value and field.options and value not in field.options:
                errors[field.key] = f"{field.label} contém uma opção inválida."
        if action == "homologate_with_reservation" and not normalized.get("reservations"):
            errors["reservations"] = "Informe as ressalvas da homologação."
        expected_decisions = {
            "analyze": {"Apta para análise"},
            "technical_validate": {"Aprovar validação", "Aprovar com ressalva"},
            "homologate": {"Homologada"},
            "homologate_with_reservation": {"Homologada com ressalvas"},
        }
        expected = expected_decisions.get(action)
        if expected and normalized.get("decision") not in expected:
            errors["decision"] = "A decisão informada não corresponde à ação selecionada."
        if action == "analyze" and normalized.get("complement") == "Sim":
            errors["complement"] = "Use Solicitar complementação para registrar as pendências."
        if errors:
            raise InstitutionalFormValidationError(errors)

        available = {
            str(self._value(field, "name")): self._value(field, "id") for field in issue_fields
        }
        custom_fields = []
        lines = [f"## {form.title}", f"Responsável pelo registro: {actor}"]
        for field in form.fields:
            value = normalized.get(field.key, "")
            if not value:
                continue
            lines.append(f"**{field.label}:** {value}")
            field_id = available.get(field.custom_field or "")
            if field_id:
                custom_fields.append({"id": int(field_id), "value": value})
        return InstitutionalRecord("\n".join(lines), custom_fields, form.document)

    def prefill(self, action: str, issue: object | None) -> dict[str, str]:
        """Reaproveita dados oficiais já presentes na issue e em seus journals."""

        form = self._forms.get(action)
        if form is None or issue is None:
            return {}
        recorded: dict[str, str] = {}
        for field in self._value(issue, "custom_fields") or []:
            name = str(self._value(field, "name") or "").casefold()
            value = self._display(self._value(field, "value"))
            if name and value:
                recorded[name] = value
        for journal in self._value(issue, "journals") or []:
            notes = str(self._value(journal, "notes") or "")
            for match in re.finditer(
                r"\*\*(?P<label>[^*:\n]+):\*\*\s*(?P<value>.*?)(?=\n\*\*|\Z)",
                notes,
                re.DOTALL,
            ):
                value = match.group("value").strip()
                if value:
                    recorded[match.group("label").strip().casefold()] = value
        result = {}
        for field in form.fields:
            for source in (field.custom_field, field.label):
                value = recorded.get(str(source or "").casefold())
                if value:
                    result[field.key] = value
                    break
        return result

    @staticmethod
    def _load(path: Path) -> dict[str, InstitutionalForm]:
        document = parse_yaml_file(path)
        raw = document.get("spec", {}).get("forms", {}) if isinstance(document, dict) else {}
        forms: dict[str, InstitutionalForm] = {}
        for action, item in raw.items():
            fields = tuple(
                InstitutionalField(
                    key=str(field["key"]),
                    label=str(field["label"]),
                    field_type=str(field.get("type", "text")),
                    required=bool(field.get("required", False)),
                    options=tuple(str(value) for value in field.get("options", [])),
                    custom_field=(
                        str(field["custom_field"]) if field.get("custom_field") else None
                    ),
                )
                for field in item.get("fields", [])
            )
            forms[str(action)] = InstitutionalForm(
                action=str(action),
                title=str(item.get("title", action)),
                document=str(item["document"]) if item.get("document") else None,
                fields=fields,
            )
        return forms

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    @staticmethod
    def _display(value: object | None) -> str:
        if value in (None, "", [], {}):
            return ""
        if isinstance(value, list):
            return ", ".join(str(item) for item in value if item not in (None, ""))
        return str(value)
