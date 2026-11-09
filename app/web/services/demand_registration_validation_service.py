from dataclasses import dataclass, field


@dataclass(frozen=True)
class DemandRegistrationValidationResult:
    """Resultado determinístico e apresentável da validação do registro."""

    valid: bool
    errors: dict[str, str] = field(default_factory=dict)


class DemandRegistrationValidationService:
    """Protege o registro contra conteúdo vazio ou evidentemente genérico."""

    _generic_values = {
        "asdf",
        "melhoria",
        "n/a",
        "nao informado",
        "não informado",
        "sistema",
        "test",
        "teste",
        "xxx",
    }

    def validate_text(
        self,
        *,
        title: str,
        description: str,
        objective: str,
        benefit: str | None,
    ) -> DemandRegistrationValidationResult:
        errors: dict[str, str] = {}
        self._validate_required(title, "title", "Informe um título específico.", errors)
        self._validate_required(
            description,
            "description",
            "Descreva o problema com informações específicas.",
            errors,
        )
        if objective.strip() and self._normalized(objective) != "não informado":
            self._validate_required(
                objective,
                "objetivo",
                "Informe o resultado esperado de forma específica.",
                errors,
            )
        if benefit and self._normalized(benefit) in self._generic_values:
            errors["beneficio_esperado"] = (
                "Descreva o benefício esperado ou deixe o campo sem preenchimento."
            )
        return DemandRegistrationValidationResult(valid=not errors, errors=errors)

    def validate_demand_tracker(
        self,
        *,
        tracker_id: int | None,
        trackers: list[object],
    ) -> DemandRegistrationValidationResult:
        demand = next(
            (
                item
                for item in trackers
                if str(getattr(item, "name", "")).strip().casefold() == "demanda"
            ),
            None,
        )
        if demand is None:
            return DemandRegistrationValidationResult(
                valid=False,
                errors={
                    "tracker_id": (
                        "O projeto selecionado não está habilitado para novas demandas PDS 2.0."
                    )
                },
            )
        if tracker_id is not None and tracker_id != getattr(demand, "id", None):
            return DemandRegistrationValidationResult(
                valid=False,
                errors={
                    "tracker_id": (
                        "Selecione o tipo de registro Demanda para iniciar o fluxo PDS 2.0."
                    )
                },
            )
        return DemandRegistrationValidationResult(valid=True)

    @classmethod
    def _validate_required(
        cls,
        value: str,
        field_name: str,
        message: str,
        errors: dict[str, str],
    ) -> None:
        if not value.strip() or cls._normalized(value) in cls._generic_values:
            errors[field_name] = message

    @staticmethod
    def _normalized(value: str) -> str:
        return " ".join(value.strip().casefold().split())
