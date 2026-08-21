"""Validação pura dos identificadores recebidos pelo futuro POST do wizard."""

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class DemandValidationResult:
    valid: bool
    errors: dict[str, str]


class DemandValidationService:
    """Valida referências locais sem acessar HTTP, FastAPI ou templates."""

    def validate(
        self,
        project_id: int | None,
        tracker_id: int | None,
        priority_id: int | None,
        assigned_to_id: int | None,
        due_date: str | None,
        projects: list[Any],
        trackers: list[Any],
        priorities: list[Any],
        users: list[Any],
    ) -> DemandValidationResult:
        errors: dict[str, str] = {}
        self._validate_id("project_id", project_id, projects, "Projeto inválido.", errors)
        self._validate_id("tracker_id", tracker_id, trackers, "Tracker inválido.", errors)
        self._validate_id("priority_id", priority_id, priorities, "Prioridade inválida.", errors)
        if assigned_to_id is not None:
            self._validate_id(
                "assigned_to_id", assigned_to_id, users, "Responsável inválido.", errors
            )
        if due_date:
            try:
                date.fromisoformat(due_date)
            except ValueError:
                errors["due_date"] = "Data prevista deve estar no formato YYYY-MM-DD."
        return DemandValidationResult(valid=not errors, errors=errors)

    @staticmethod
    def _validate_id(
        field: str,
        value: int | None,
        items: list[Any],
        message: str,
        errors: dict[str, str],
    ) -> None:
        identifiers = {
            item.get("id") if isinstance(item, dict) else getattr(item, "id", None)
            for item in items
        }
        if value is None or value not in identifiers:
            errors[field] = message
