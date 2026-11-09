"""Critérios de aceite estruturados persistidos no campo Redmine já existente."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class AcceptanceCriterion:
    order: int
    description: str
    required: bool = True


class AcceptanceCriteriaValidationError(ValueError):
    """Entrada estruturada inválida, sem produzir escrita parcial."""


class AcceptanceCriteriaService:
    """Converte UI estruturada em texto legível e compatível com o Redmine."""

    HEADER = "## Critérios de aceite estruturados — GovFlow v1"
    _LINE = re.compile(
        r"^\s*(?:\d+[.)]|[-*])?\s*\[(Obrigatório|Opcional)\]\s*(.+?)\s*$",
        re.IGNORECASE,
    )

    def from_json(self, raw: str) -> tuple[AcceptanceCriterion, ...]:
        try:
            items = json.loads(raw)
        except (json.JSONDecodeError, TypeError) as error:
            raise AcceptanceCriteriaValidationError(
                "Os critérios de aceite estruturados são inválidos."
            ) from error
        if not isinstance(items, list) or not items or len(items) > 50:
            raise AcceptanceCriteriaValidationError(
                "Informe entre 1 e 50 critérios de aceite."
            )
        criteria = []
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise AcceptanceCriteriaValidationError(
                    "Cada critério deve possuir descrição e classificação."
                )
            description = str(item.get("description") or "").strip()
            if not description:
                raise AcceptanceCriteriaValidationError(
                    f"O critério {index} precisa de uma descrição."
                )
            if len(description) > 1000:
                raise AcceptanceCriteriaValidationError(
                    f"A descrição do critério {index} excede 1000 caracteres."
                )
            criteria.append(
                AcceptanceCriterion(
                    order=index,
                    description=description,
                    required=bool(item.get("required", True)),
                )
            )
        return tuple(criteria)

    def parse(self, raw: str | None) -> tuple[AcceptanceCriterion, ...]:
        value = (raw or "").strip()
        if not value:
            return ()
        structured = []
        for line in value.splitlines():
            match = self._LINE.match(line)
            if match:
                structured.append(
                    AcceptanceCriterion(
                        order=len(structured) + 1,
                        description=match.group(2).strip(),
                        required=match.group(1).casefold().startswith("obrig"),
                    )
                )
        if structured:
            return tuple(structured)

        legacy = []
        for line in value.splitlines():
            description = re.sub(r"^\s*(?:\d+[.)]|[-*])\s*", "", line).strip()
            if description and not description.startswith("##"):
                legacy.append(
                    AcceptanceCriterion(
                        order=len(legacy) + 1,
                        description=description,
                        required=True,
                    )
                )
        if not legacy:
            legacy.append(AcceptanceCriterion(1, value, True))
        return tuple(legacy)

    def serialize(self, criteria: tuple[AcceptanceCriterion, ...]) -> str:
        if not criteria:
            raise AcceptanceCriteriaValidationError(
                "Informe pelo menos um critério de aceite."
            )
        lines = [self.HEADER]
        for index, criterion in enumerate(criteria, start=1):
            classification = "Obrigatório" if criterion.required else "Opcional"
            lines.append(f"{index}. [{classification}] {criterion.description.strip()}")
        return "\n".join(lines)

