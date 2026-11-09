"""Avaliação central dos gates PDS contra dados confirmados pelo Redmine."""

from __future__ import annotations

import re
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
    }
    _JOURNAL_SOURCES = {
        "implementation_summary": ("Conclusão da Execução", "Resumo do que foi executado"),
        "release_build": ("Conclusão da Execução", "Versão, build ou release"),
        "review_evidence": ("Conclusão da Execução", "Revisão técnica ou por pares"),
        "basic_tests": ("Conclusão da Execução", "Testes básicos executados"),
        "acceptance_evidence": (
            "Conclusão da Execução",
            "Critérios aplicáveis verificados",
        ),
        "implementation_evidence": ("Conclusão da Execução", "Evidências técnicas"),
        "technical_version": ("Validação Técnica", "Versão validada"),
        "technical_environment": ("Validação Técnica", "Ambiente validado"),
        "technical_acceptance": (
            "Validação Técnica",
            "Resultado dos critérios de aceite",
        ),
        "technical_evidence": ("Validação Técnica", "Evidências e referências"),
        "technical_result": ("Validação Técnica", "Decisão"),
        "homologation_approved": ("Homologação", "Resultado"),
        "deployment_plan": ("Registro de Implantação", "Plano de implantação"),
        "rollback_plan": ("Registro de Implantação", "Plano de rollback"),
        "security_assessment": ("Registro de Implantação", "Verificação de segurança"),
        "operational_readiness": ("Registro de Implantação", "Preparação da operação"),
        "deployment_evidence": ("Registro de Implantação", "Evidências da implantação"),
        "deployment_result": ("Registro de Implantação", "Resultado da implantação"),
        "deployed_version": ("Registro de Implantação", "Versão implantada"),
        "initial_monitoring": ("Registro de Implantação", "Monitoramento inicial"),
        "receipt_evidence": ("Preparação do Recebimento", "Evidências de recebimento"),
        "receipt_acceptance": ("Preparação do Recebimento", "Aceite da entrega"),
        "receipt_measurement": ("Preparação do Recebimento", "Medição realizada"),
        "receipt_sla": ("Preparação do Recebimento", "Verificação de SLA"),
        "receipt_opinion": ("Preparação do Recebimento", "Parecer de recebimento"),
        "receipt_documentation": (
            "Preparação do Recebimento",
            "Documentação conferida",
        ),
        "final_documentation": ("Encerramento Institucional", "Documentação final"),
        "remaining_pendings": ("Encerramento Institucional", "Pendências remanescentes"),
        "operations_handoff": (
            "Encerramento Institucional",
            "Transição para operação ou sustentação",
        ),
        "lessons_learned": ("Encerramento Institucional", "Lições aprendidas"),
        "closing_evidence": ("Encerramento Institucional", "Evidências de encerramento"),
    }
    _ACCEPTED_VALUES = {
        "technical_result": {"Aprovar validação", "Aprovar com ressalva"},
        "homologation_approved": {"Homologada", "Homologada com ressalvas"},
        "deployment_result": {"Implantada com sucesso", "Implantada com ressalvas"},
        "receipt_acceptance": {"Aceita", "Aceita com ressalvas"},
        "receipt_sla": {"Atendido", "Não aplicável"},
    }
    _TRANSITION_GATES = {
        "triage": "G1",
        "prioritize": "G2",
        "start_execution": "G3",
        "send_to_validation": "G4",
        "technical_validate": "G5",
        "deploy": "G6",
        "send_to_receipt": "G7",
        "record_receipt": "G8",
    }

    def __init__(self, gates: dict[str, dict[str, object]] | None = None) -> None:
        self._gates = gates if gates is not None else self._load_gates()

    def for_action(self, action: str, issue: Issue) -> GateEvaluation | None:
        gate = self._TRANSITION_GATES.get(action)
        return self.evaluate(gate, issue) if gate else None

    @classmethod
    def gate_for_action(cls, action: str) -> str | None:
        """Expõe a associação real de transição e gate para interfaces consultivas."""

        return cls._TRANSITION_GATES.get(action)

    @classmethod
    def form_can_supply(
        cls, requirement: str, fields: tuple[object, ...], issue: Issue
    ) -> bool:
        """Indica se o formulário da própria ação pode completar um requisito pendente."""

        labels = {str(getattr(field, "label", "")) for field in fields}
        custom_fields = {str(getattr(field, "custom_field", "")) for field in fields}
        source = cls._JOURNAL_SOURCES.get(requirement)
        if source is not None:
            return source[1] in labels
        if requirement == "technical_checklist":
            return all(
                any(label.startswith(f"VT{index:02d} -") for label in labels)
                for index in range(1, 11)
            )
        mapped_field = cls._FIELD_SOURCES.get(requirement)
        available_fields = {
            str(field.get("name")) for field in issue.custom_fields or []
        }
        return bool(
            mapped_field
            and mapped_field in custom_fields
            and mapped_field in available_fields
        )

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
        if name == "technical_checklist":
            return self._technical_checklist(issue)
        journal_source = self._JOURNAL_SOURCES.get(name)
        if journal_source is not None:
            marker, label = journal_source
            value = self._journal_value(issue, marker, label)
            accepted = self._ACCEPTED_VALUES.get(name)
            if accepted is not None and value not in accepted:
                expected = " ou ".join(sorted(accepted))
                return GateRequirement(
                    name,
                    GateState.FAIL,
                    f"{label} deve indicar {expected}.",
                )
            return self._value(name, value, label)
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

    def _technical_checklist(self, issue: Issue) -> GateRequirement:
        accepted = {"Conforme", "Não aplicável"}
        missing = []
        for index in range(1, 11):
            label_prefix = f"VT{index:02d} -"
            value = self._journal_value_by_prefix(issue, "Validação Técnica", label_prefix)
            if value not in accepted:
                missing.append(f"VT{index:02d}")
        if missing:
            return GateRequirement(
                "technical_checklist",
                GateState.FAIL,
                "Checklist técnico incompleto ou não conforme: " + ", ".join(missing) + ".",
            )
        return GateRequirement(
            "technical_checklist",
            GateState.PASS,
            "Checklist técnico conforme.",
        )

    @staticmethod
    def _journal_value(issue: Issue, marker: str, label: str) -> str | None:
        pattern = re.compile(
            rf"\*\*{re.escape(label)}:\*\*\s*(?P<value>.*?)(?=\n\*\*|\Z)",
            re.DOTALL,
        )
        for journal in reversed(issue.journals or []):
            notes = str(journal.get("notes") or "") if isinstance(journal, dict) else str(
                getattr(journal, "notes", "") or ""
            )
            if marker.casefold() not in notes.casefold():
                continue
            match = pattern.search(notes)
            if match:
                return match.group("value").strip()
        return None

    @staticmethod
    def _journal_value_by_prefix(issue: Issue, marker: str, prefix: str) -> str | None:
        pattern = re.compile(
            rf"\*\*{re.escape(prefix)}[^:]*:\*\*\s*(?P<value>.*?)(?=\n\*\*|\Z)",
            re.DOTALL,
        )
        for journal in reversed(issue.journals or []):
            notes = str(journal.get("notes") or "") if isinstance(journal, dict) else str(
                getattr(journal, "notes", "") or ""
            )
            if marker.casefold() not in notes.casefold():
                continue
            match = pattern.search(notes)
            if match:
                return match.group("value").strip()
        return None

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
