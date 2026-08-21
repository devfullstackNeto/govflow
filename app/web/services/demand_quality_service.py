from dataclasses import dataclass


@dataclass(frozen=True)
class QualityAlert:
    code: str
    severity: str
    message: str


class DemandQualityService:
    """Valida qualidade textual com regras determinísticas, sem IA generativa."""

    def evaluate(
        self,
        *,
        description: str,
        objective: str,
        urgency: str,
        urgency_justification: str,
        evidence: str,
        assigned_to_id: int | None,
    ) -> list[QualityAlert]:
        alerts: list[QualityAlert] = []
        if len(description.strip()) < 40:
            alerts.append(
                QualityAlert(
                    "context",
                    "Atenção",
                    "Contexto insuficiente; descreva situação atual, pessoas afetadas e impacto.",
                )
            )
        if len(objective.strip()) < 25:
            alerts.append(
                QualityAlert(
                    "objective",
                    "Atenção",
                    "Objetivo muito curto; informe resultado mensurável ou verificável.",
                )
            )
        if urgency in {"Alta", "Urgente"} and len(urgency_justification.strip()) < 20:
            alerts.append(
                QualityAlert("urgency", "Alta", "Urgência elevada exige justificativa contextual.")
            )
        if not evidence.strip():
            alerts.append(
                QualityAlert("evidence", "Informativa", "Nenhuma evidência foi descrita.")
            )
        if assigned_to_id is None:
            alerts.append(QualityAlert("owner", "Atenção", "Responsável inicial não definido."))
        return alerts
