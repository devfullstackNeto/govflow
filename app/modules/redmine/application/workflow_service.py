"""Transições institucionais resolvidas contra o catálogo real do Redmine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity import AuthorizationService, CurrentUser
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
        "correct_delivery": "Em Correção",
        "reject_to_correction": "Em Correção",
        "request_complement": "Em Complementação",
        "report_blocker": "Bloqueada",
        "block": "Bloqueada",
        "cancel": "Cancelada",
        "mark_duplicate": "Duplicada",
        "reject": "Rejeitada",
        "reject_homologation": "Rejeitada",
        "reopen": "Em Triagem",
    }

    def __init__(
        self,
        writer: IssueWriter,
        reader: RedmineReadService,
        states: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        self._writer = writer
        self._reader = reader
        self._states = states or self._load_states()

    def transition(
        self,
        issue_id: int,
        user: CurrentUser,
        action: str,
        notes: str | None = None,
    ) -> TransitionResult:
        if not AuthorizationService().can(user, action):
            raise PermissionError(f"{user.role} não possui permissão para {action}.")
        target_state = self._TARGETS.get(action)
        if target_state is None:
            raise WorkflowTransitionError(
                "A ação solicitada não define uma transição institucional."
            )
        target = self._resolve_status(target_state, self._reader.demand_options()[2])
        changes: dict[str, object] = {"status_id": target.id}
        if notes and notes.strip():
            changes["notes"] = notes.strip()
        self._writer.update(issue_id, changes)
        issue = self._reader.issue(issue_id)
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
