"""Cálculo e recomendação centralizados do WSJF institucional."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


class InstitutionalPriorityValidationError(ValueError):
    """Componentes de priorização ausentes ou fora da escala institucional."""


@dataclass(frozen=True)
class InstitutionalPriority:
    business_value: int
    urgency: int
    risk_reduction: int
    size: int
    score: Decimal
    recommendation: str

    @property
    def formatted_score(self) -> str:
        return f"{self.score:.2f}".replace(".", ",")


class InstitutionalPriorityService:
    """Aplica uma única fórmula institucional; a decisão final continua humana."""

    def calculate(
        self,
        business_value: object,
        urgency: object,
        risk_reduction: object,
        size: object,
    ) -> InstitutionalPriority:
        values = tuple(
            self._component(name, value)
            for name, value in (
                ("Valor", business_value),
                ("Urgência", urgency),
                ("Risco/oportunidade", risk_reduction),
                ("Tamanho", size),
            )
        )
        score = (
            Decimal(values[0] + values[1] + values[2]) / Decimal(values[3])
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return InstitutionalPriority(*values, score, self._band(score))

    def normalize_record(self, values: dict[str, str]) -> InstitutionalPriority:
        result = self.calculate(
            values.get("wsjf_business_value"),
            values.get("wsjf_urgency"),
            values.get("wsjf_risk_reduction"),
            values.get("wsjf_size"),
        )
        values["wsjf_score"] = result.formatted_score
        values["wsjf_band"] = result.recommendation
        return result

    @staticmethod
    def _component(name: str, value: object) -> int:
        try:
            number = int(str(value or "").strip())
        except ValueError as error:
            raise InstitutionalPriorityValidationError(
                f"{name} deve ser informado na escala de 1 a 5."
            ) from error
        if number not in range(1, 6):
            raise InstitutionalPriorityValidationError(
                f"{name} deve estar na escala de 1 a 5."
            )
        return number

    @staticmethod
    def _band(score: Decimal) -> str:
        if score >= Decimal("8"):
            return "Muito alta"
        if score >= Decimal("5"):
            return "Alta"
        if score >= Decimal("3"):
            return "Média"
        if score >= Decimal("1.5"):
            return "Baixa"
        return "Muito baixa"
