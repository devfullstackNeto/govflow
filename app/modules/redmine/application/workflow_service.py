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
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.infrastructure.operational_diagnostics import operational_diagnostics
from app.modules.redmine.providers.issue_writer import IssueWriter


class WorkflowTransitionError(ValueError):
    """Erro explicável de configuração, estado ou política de transição."""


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
        "report_blocker": "Bloqueada",
        "block": "Bloqueada",
        "cancel": "Cancelada",
        "mark_duplicate": "Duplicada",
        "reject": "Rejeitada",
        "reject_homologation": "Rejeitada",
        "block_homologation": "Bloqueada",
        "reopen": "Em Triagem",
    }

    def __init__(
        self,
        writer: IssueWriter,
        reader: RedmineReadService,
        states: dict[str, tuple[str, ...]] | None = None,
        transitions: dict[str, tuple[str, ...]] | None = None,
        gate_service: GateService | None = None,
    ) -> None:
        self._writer = writer
        self._reader = reader
        self._states = states or self._load_states()
        self._transitions = transitions or self._load_transitions()
        self._gates = gate_service or GateService()

    def transition(
        self,
        issue_id: int,
        user: CurrentUser,
        action: str,
        notes: str | None = None,
        gate_exception: GateException | None = None,
    ) -> TransitionResult:
        if not AuthorizationService().can(user, action):
            raise PermissionError(f"{user.role} não possui permissão para {action}.")
        target_state = self._TARGETS.get(action)
        if target_state is None:
            raise WorkflowTransitionError(
                "A ação solicitada não define uma transição institucional."
            )
        issue_before = self._reader.issue(issue_id)
        if IssueClassificationService().classify(issue_before) is not IssueClassification.PDS:
            raise WorkflowTransitionError(
                "Este registro pertence ao legado SEMA e não recebe comandos do PDS 2.0."
            )
        current_state = self._macro_state(issue_before)
        allowed_targets = self._transitions.get(current_state, ())
        if target_state not in allowed_targets:
            raise WorkflowTransitionError(
                f"A transição de '{current_state}' para '{target_state}' não é permitida."
            )
        evaluation = self._gates.for_action(action, issue_before)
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
        target = self._resolve_status(target_state, self._reader.demand_options()[2])
        changes: dict[str, object] = {"status_id": target.id}
        if notes and notes.strip():
            changes["notes"] = notes.strip()
        self._writer.update(issue_id, changes)
        issue = self._reader.issue(issue_id)
        if int(issue.status.get("id") or 0) != target.id:
            observed = str(issue.status.get("name") or "não informado")
            raise WorkflowTransitionError(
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
    def _load_states() -> dict[str, tuple[str, ...]]:
        document = parse_yaml_file(Path("configs/sema/pds_workflow.yaml"))
        raw_states = (
            document.get("spec", {}).get("states", {}) if isinstance(document, dict) else {}
        )
        if not isinstance(raw_states, dict):
            return {}
        return {
            str(state): tuple(str(name) for name in names)
            for state, names in raw_states.items()
            if isinstance(names, list)
        }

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
