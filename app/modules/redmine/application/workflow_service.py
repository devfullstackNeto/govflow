"""Transições institucionais resolvidas contra o catálogo real do Redmine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity import AuthorizationService, CurrentUser
from app.modules.redmine.application.gate_service import (
    GateBlockedError,
    GateException,
    GateService,
)
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.models import Issue, IssueStatus
from app.modules.redmine.application.pds_status import load_status_aliases
from app.modules.redmine.application.read_service import (
    RedmineReadService,
    confirm_updated_issue,
    require_issue_version,
)
from app.modules.redmine.application.suspension_service import SuspensionService
from app.modules.redmine.infrastructure.operational_diagnostics import operational_diagnostics
from app.modules.redmine.providers.issue_writer import IssueWriter


class WorkflowTransitionError(ValueError):
    """Erro explicável de configuração, estado ou política de transição."""


class WorkflowOutcomeConflict(WorkflowTransitionError):
    """A escrita não apresentou o estado esperado na releitura oficial."""


@dataclass(frozen=True)
class TransitionResult:
    issue: Issue
    action: str
    target_state: str
    target_status_id: int


class RedmineWorkflowService:
    """Executa mudanças de status sem criar nem presumir IDs do Redmine."""

    _TARGETS = {
        "triage": "Em Triagem",
        "analyze": "Em Análise / Refinamento",
        "refine": "Em Análise / Refinamento",
        "prioritize": "Priorizada / Backlog",
        "plan": "Planejada / Autorizada",
        "start_execution": "Em Execução",
        "send_to_validation": "Em Validação Técnica",
        "technical_validate": "Em Homologação",
        "homologate": "Pronta para Implantação",
        "homologate_with_reservation": "Pronta para Implantação",
        "deploy": "Em Produção / Monitoramento",
        "send_to_receipt": "Em Recebimento",
        "record_receipt": "Encerrada",
        "correct_delivery": "Em Correção",
        "reject_to_correction": "Em Correção",
        "request_complement": "Em Complementação",
        "complement_demand": "Em Triagem",
        "report_blocker": "Bloqueada",
        "block": "Bloqueada",
        "resume_execution": "Em Execução",
        "suspend_demand": "Suspensa",
        "cancel": "Cancelada",
        "mark_duplicate": "Duplicada",
        "reject": "Rejeitada",
        "reject_homologation": "Rejeitada",
        "block_homologation": "Bloqueada",
        "reopen": "Em Triagem",
    }
    _SPECIFIC_ORIGINS = {
        "triage": "Registrada",
        "complement_demand": "Em Complementação",
        "resume_execution": "Bloqueada",
        "reject_homologation": "Em Homologação",
        "block_homologation": "Em Homologação",
        "reopen": "Encerrada",
    }

    @classmethod
    def target_state_for_action(cls, action: str) -> str | None:
        """Expõe o destino institucional sem duplicar a matriz em outras interfaces."""

        return cls._TARGETS.get(action)

    @classmethod
    def action_is_configured_for_status(cls, status: str, action: str) -> bool:
        """Confirma a ação contra os estados e transições declarativos do PDS."""

        if action == "resume_demand":
            return status == "Suspensa"
        target = cls._TARGETS.get(action)
        if target is None:
            return False
        current_state = next(
            (
                state
                for state, aliases in cls._load_states().items()
                if status in aliases
            ),
            None,
        )
        return bool(
            current_state and target in cls._load_transitions().get(current_state, ())
            and cls._SPECIFIC_ORIGINS.get(action, current_state) == current_state
        )

    def __init__(
        self,
        writer: IssueWriter,
        reader: RedmineReadService,
        states: dict[str, tuple[str, ...]] | None = None,
        transitions: dict[str, tuple[str, ...]] | None = None,
        gate_service: GateService | None = None,
        *,
        expected_issue: Issue | None = None,
    ) -> None:
        self._writer = writer
        self._reader = reader
        self._states = states or self._load_states()
        self._transitions = transitions or self._load_transitions()
        self._gates = gate_service or GateService()
        self._expected_issue = expected_issue

    def transition(
        self,
        issue_id: int,
        user: CurrentUser,
        action: str,
        notes: str | None = None,
        gate_exception: GateException | None = None,
        evidence_applicable: bool = False,
        evidence_reference: str | None = None,
        *,
        record_changes: dict[str, object] | None = None,
        original_issue_id: int | None = None,
    ) -> TransitionResult:
        if user.demo and not AuthorizationService().can(user, action):
            raise PermissionError(f"{user.role} não possui permissão para {action}.")
        target_state = self._TARGETS.get(action)
        if target_state is None and action != "resume_demand":
            raise WorkflowTransitionError(
                "A ação solicitada não define uma transição institucional."
            )
        issue_before = self._reader.issue(issue_id)
        require_issue_version(issue_before, self._expected_issue)
        if not user.demo and not AuthorizationService().can(user, action, issue_before):
            raise PermissionError(f"{user.role} não possui permissão para {action}.")
        if IssueClassificationService().classify(issue_before) is not IssueClassification.PDS:
            raise WorkflowTransitionError(
                "Este registro pertence ao legado SEMA e não recebe comandos do PDS 2.0."
            )
        current_state = self._macro_state(issue_before)
        if action in {"request_complement", "complement_demand"} and not (notes or "").strip():
            raise WorkflowTransitionError("Informe as pendências ou a resposta da complementação.")
        statuses = self._reader.demand_options()[2]
        suspension = None
        if action == "resume_demand":
            suspension = SuspensionService().current(issue_before, statuses)
            if suspension is None:
                raise WorkflowTransitionError(
                    "A origem da suspensão não está confirmada no histórico do Redmine."
                )
            target_state = suspension.origin_state
        allowed_targets = self._transitions.get(current_state, ())
        if (
            target_state not in allowed_targets
            or self._SPECIFIC_ORIGINS.get(action, current_state) != current_state
        ):
            raise WorkflowTransitionError(
                f"A transição de '{current_state}' para '{target_state}' não é permitida."
            )
        record = record_changes or {}
        if set(record) - {"notes", "custom_fields", "priority_id"}:
            raise WorkflowTransitionError("O registro contém atributos não permitidos.")
        proposed = self._with_record(issue_before, record) if record else issue_before
        evaluation = self._gates.for_action(action, proposed)
        if (
            evaluation is not None
            and not evaluation.passed
            and not self._gates.validate_exception(
                evaluation,
                gate_exception,
                user,
            )
        ):
            raise GateBlockedError(evaluation)
        target = self._resolve_status(target_state, statuses)
        if action == "suspend_demand":
            if not notes or not notes.strip():
                raise WorkflowTransitionError("O motivo da suspensão é obrigatório.")
            notes = (
                "## Suspensão institucional GovFlow/SEMA\n"
                f"Macroetapa de origem: {current_state}\n"
                f"Motivo da suspensão: {notes.strip()}\n"
                f"Responsável atual: {self._name(issue_before.assigned_to)}\n"
                f"Decisão registrada por: {user.name}"
            )
        elif action == "resume_demand":
            if not notes or not notes.strip():
                raise WorkflowTransitionError("O motivo da retomada é obrigatório.")
            reference = (evidence_reference or "").strip()
            if evidence_applicable and not reference:
                raise WorkflowTransitionError(
                    "Informe a evidência aplicável registrada no Redmine."
                )
            if evidence_applicable and reference not in {
                str(value)
                for attachment in issue_before.attachments or []
                for value in (attachment.id, attachment.filename, attachment.content_url)
                if value is not None
            }:
                raise WorkflowTransitionError(
                    "A evidência indicada não está vinculada à demanda no Redmine."
                )
            notes = (
                "## Retomada de suspensão GovFlow/SEMA\n"
                f"Macroetapa de retorno: {suspension.origin_state}\n"
                f"Suspensão em: {suspension.created_at}\n"
                f"Motivo original: {suspension.reason}\n"
                f"Responsável preservado: {suspension.responsible}\n"
                f"Motivo da retomada: {notes.strip()}\n"
                f"Responsável pela decisão: {user.name}\n"
                f"Evidência da retomada: {reference if evidence_applicable else 'Não aplicável'}"
            )
        changes: dict[str, object] = {**record, "status_id": target.id}
        if notes and notes.strip() and "notes" not in record:
            changes["notes"] = notes.strip()
        if action == "mark_duplicate":
            if original_issue_id is None or original_issue_id <= 0 or original_issue_id == issue_id:
                raise WorkflowTransitionError("Informe uma demanda original válida e diferente.")
            original = self._reader.issue(original_issue_id)
            if original.id != original_issue_id or not AuthorizationService().can(
                user, "view_demand", original
            ):
                raise PermissionError("A demanda original não está disponível para seu perfil.")
            if not any(
                relation.get("relation_type") == "duplicates"
                and relation.get("issue_id") == issue_id
                and relation.get("issue_to_id") == original_issue_id
                for relation in issue_before.relations or []
            ):
                self._writer.create_relation(issue_id, original_issue_id)
        self._writer.update(issue_id, changes)
        issue = confirm_updated_issue(self._reader, issue_id)
        if int(issue.status.get("id") or 0) != target.id:
            observed = str(issue.status.get("name") or "não informado")
            raise WorkflowOutcomeConflict(
                f"O Redmine não confirmou a transição para '{target_state}'. "
                f"Estado observado: '{observed}'."
            )
        operational_diagnostics.record_write(issue_id, user.name, action)
        operational_diagnostics.record_read(issue_id)
        return TransitionResult(
            issue=issue,
            action=action,
            target_state=target_state,
            target_status_id=target.id,
        )

    def _with_record(self, issue: Issue, record: dict[str, object]) -> Issue:
        proposed = issue.model_copy(deep=True)
        if record.get("notes"):
            proposed.journals = [*(proposed.journals or []), {"notes": record["notes"]}]
        if fields := record.get("custom_fields"):
            by_id = {int(field["id"]): field for field in proposed.custom_fields or []}
            for field in fields:
                identifier = int(field["id"])
                by_id[identifier] = {**by_id.get(identifier, {}), **field}
            proposed.custom_fields = list(by_id.values())
        if "priority_id" in record:
            priority = next(
                (
                    item for item in self._reader.demand_options()[1]
                    if item.id == record["priority_id"]
                ),
                None,
            )
            if priority is None:
                raise WorkflowTransitionError("A prioridade do registro não está no catálogo.")
            proposed.priority = {"id": priority.id, "name": priority.name}
        return proposed

    def _resolve_status(self, state: str, statuses: list[IssueStatus]) -> IssueStatus:
        configured_names = self._states.get(state)
        if not configured_names:
            raise WorkflowTransitionError(
                f"O macroestado '{state}' não está configurado para o ambiente institucional."
            )
        for name in configured_names:
            match = next((status for status in statuses if status.name == name), None)
            if match is not None:
                return match
        raise WorkflowTransitionError(
            f"Nenhum status Redmine configurado para '{state}' foi encontrado no ambiente."
        )

    def _macro_state(self, issue: Issue) -> str:
        current_name = str(issue.status.get("name") or "")
        for state, aliases in self._states.items():
            if current_name in aliases:
                return state
        raise WorkflowTransitionError(
            f"O status atual '{current_name or 'não informado'}' não possui mapeamento PDS."
        )

    @staticmethod
    def _name(value: dict[str, object] | None) -> str:
        return str(value.get("name") or "Não informado") if value else "Não informado"

    @staticmethod
    def _load_states() -> dict[str, tuple[str, ...]]:
        return load_status_aliases()

    @staticmethod
    def _load_transitions() -> dict[str, tuple[str, ...]]:
        document = parse_yaml_file(Path("configs/sema/pds_transitions.yaml"))
        raw = document.get("spec", {}).get("transitions", {}) if isinstance(document, dict) else {}
        if not isinstance(raw, dict):
            return {}
        return {
            str(state): tuple(str(target) for target in targets)
            for state, targets in raw.items()
            if isinstance(targets, list)
        }
