"""Avaliação central dos gates PDS contra dados confirmados pelo Redmine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity import AuthorizationService, CurrentUser
from app.modules.redmine.application.models import Issue


class GateState(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


class GateBlockedError(ValueError):
    """A transição não pode prosseguir até que o gate seja atendido."""

    def __init__(self, evaluation: GateEvaluation) -> None:
        super().__init__(f"Transição bloqueada pelo {evaluation.gate} — {evaluation.name}.")
        self.evaluation = evaluation


@dataclass(frozen=True)
class GateException:
    """Exceção deliberada, sem atalho genérico de força de transição."""

    gate: str
    reason: str
    risk: str
    impact: str
    compensating_control: str
    responsible: str
    approver: str
    regularization_due_date: str
    evidence: str


@dataclass(frozen=True)
class GateRequirement:
    name: str
    state: GateState
    message: str

    @property
    def passed(self) -> bool:
        return self.state == GateState.PASS


@dataclass(frozen=True)
class GateEvaluation:
    gate: str
    name: str
    requirements: tuple[GateRequirement, ...]

    @property
    def passed(self) -> bool:
        return all(requirement.passed for requirement in self.requirements)


class GateService:
    """Não cria evidências: apenas avalia fontes reais já disponíveis na issue."""

    _FIELD_SOURCES = {
        "requester_area": "Área Solicitante",
        "urgency": "Urgência Declarada",
        "acceptance_criteria": "Critérios de Aceite",
        "technical_evidence": "VT04 Evidências anexadas",
        "homologation_evidence": "Evidência de Homologação",
        "deployment_evidence": "Evidência de Implantação",
        "receipt_evidence": "Evidência de Recebimento",
        "closing_evidence": "Parecer Fiscal",
    }
    _TRANSITION_GATES = {
        "triage": "G1",
        "prioritize": "G2",
        "start_execution": "G3",
        "send_to_validation": "G4",
        "technical_validate": "G5",
        "homologate": "G6",
        "homologate_with_reservation": "G6",
        "send_to_receipt": "G7",
        "record_receipt": "G8",
    }

    def __init__(self, gates: dict[str, dict[str, object]] | None = None) -> None:
        self._gates = gates if gates is not None else self._load_gates()

    def for_action(self, action: str, issue: Issue) -> GateEvaluation | None:
        gate = self._TRANSITION_GATES.get(action)
        return self.evaluate(gate, issue) if gate else None

    def evaluate(self, gate: str, issue: Issue) -> GateEvaluation:
        policy = self._gates.get(gate)
        if policy is None:
            return GateEvaluation(
                gate,
                "Gate não configurado",
                (GateRequirement("configuration", GateState.UNKNOWN, "Gate não configurado."),),
            )
        names = policy.get("requirements", [])
        requirements = tuple(self._requirement(str(name), issue) for name in names)
        return GateEvaluation(gate, str(policy.get("name", gate)), requirements)

    def validate_exception(
        self,
        evaluation: GateEvaluation,
        exception: GateException | None,
        user: CurrentUser,
    ) -> bool:
        """Aceita somente exceção completa, no gate correto e por Governança/Admin."""

        if exception is None:
            return False
        if not AuthorizationService().can(user, "manage_exception"):
            raise PermissionError("O perfil atual não pode aprovar exceção de gate.")
        if exception.gate != evaluation.gate:
            raise ValueError("A exceção não corresponde ao gate avaliado.")
        values = (
            exception.reason,
            exception.risk,
            exception.impact,
            exception.compensating_control,
            exception.responsible,
            exception.approver,
            exception.regularization_due_date,
            exception.evidence,
        )
        if not all(value.strip() for value in values):
            raise ValueError("A exceção de gate deve conter todos os campos obrigatórios.")
        return True

    def _requirement(self, name: str, issue: Issue) -> GateRequirement:
        if name == "description":
            return self._value(name, issue.description, "Descrição")
        if name == "scope":
            return self._value(name, issue.subject, "Escopo inicial")
        if name == "priority":
            return self._value(name, self._name(issue.priority), "Prioridade")
        if name == "assignee":
            return self._value(name, self._name(issue.assigned_to), "Responsável")
        if name == "implementation_evidence":
            if issue.journals is None:
                return GateRequirement(name, GateState.UNKNOWN, "Journals não disponíveis.")
            return self._value(name, issue.journals, "Evidência de implementação")
        source = self._FIELD_SOURCES.get(name)
        if source is None:
            return GateRequirement(name, GateState.UNKNOWN, "Fonte de validação não configurada.")
        fields = issue.custom_fields
        if fields is None:
            return GateRequirement(name, GateState.UNKNOWN, f"Campo '{source}' não retornado.")
        field = next((item for item in fields if item.get("name") == source), None)
        if field is None:
            return GateRequirement(name, GateState.UNKNOWN, f"Campo '{source}' não configurado.")
        return self._value(name, field.get("value"), source)

    @staticmethod
    def _value(name: str, value: object | None, label: str) -> GateRequirement:
        if value in (None, "", [], {}):
            return GateRequirement(name, GateState.FAIL, f"{label} ausente.")
        return GateRequirement(name, GateState.PASS, f"{label} disponível.")

    @staticmethod
    def _name(value: dict[str, object] | None) -> object | None:
        return value.get("name") if value else None

    @staticmethod
    def _load_gates() -> dict[str, dict[str, object]]:
        document = parse_yaml_file(Path("configs/sema/pds_gates.yaml"))
        gates = document.get("spec", {}).get("gates", {}) if isinstance(document, dict) else {}
        return gates if isinstance(gates, dict) else {}
