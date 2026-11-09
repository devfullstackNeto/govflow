"""Operações institucionais que exigem contexto antes de alterar uma issue."""

from app.modules.identity import CurrentUser
from app.modules.redmine.application.models import Issue
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.modules.redmine.providers.issue_writer import IssueWriter


class GovernedOperationsService:
    """Converte intenções de negócio em notas e transições confirmadas."""

    def __init__(self, workflow: RedmineWorkflowService, writer: IssueWriter) -> None:
        self._workflow = workflow
        self._writer = writer

    def cancel(self, issue_id: int, user: CurrentUser, reason: str) -> Issue:
        return self._transition(issue_id, user, "cancel", "Cancelamento", reason)

    def block(
        self,
        issue_id: int,
        user: CurrentUser,
        reason: str,
        unblock_owner: str | None = None,
    ) -> Issue:
        detail = self._required("Bloqueio", reason)
        if unblock_owner and unblock_owner.strip():
            detail = f"{detail}\nResponsável pelo desbloqueio: {unblock_owner.strip()}"
        return self._workflow.transition(issue_id, user, "block", detail).issue

    def request_complement(self, issue_id: int, user: CurrentUser, pending: str) -> Issue:
        return self._transition(issue_id, user, "request_complement", "Pendências", pending)

    def complement_demand(self, issue_id: int, user: CurrentUser, response: str) -> Issue:
        return self._transition(
            issue_id,
            user,
            "complement_demand",
            "Complementação respondida",
            response,
        )

    def reject(self, issue_id: int, user: CurrentUser, reason: str) -> Issue:
        return self._transition(issue_id, user, "reject", "Rejeição", reason)

    def reopen(self, issue_id: int, user: CurrentUser, reason: str) -> Issue:
        return self._transition(issue_id, user, "reopen", "Reabertura", reason)

    def suspend(self, issue_id: int, user: CurrentUser, reason: str) -> Issue:
        if not reason or not reason.strip():
            raise ValueError("Informe o motivo da suspensão.")
        return self._workflow.transition(
            issue_id, user, "suspend_demand", reason.strip()
        ).issue

    def resume_suspended(
        self,
        issue_id: int,
        user: CurrentUser,
        reason: str,
        evidence_applicable: bool = False,
        evidence_reference: str | None = None,
    ) -> Issue:
        if not reason or not reason.strip():
            raise ValueError("Informe o motivo da retomada.")
        return self._workflow.transition(
            issue_id,
            user,
            "resume_demand",
            reason.strip(),
            evidence_applicable=evidence_applicable,
            evidence_reference=evidence_reference,
        ).issue

    def mark_duplicate(
        self,
        issue_id: int,
        user: CurrentUser,
        original_issue_id: int | None,
        reason: str,
    ) -> Issue:
        if original_issue_id is None or original_issue_id <= 0:
            raise ValueError("A demanda original relacionada é obrigatória.")
        if original_issue_id == issue_id:
            raise ValueError("A demanda original deve ser diferente da demanda atual.")
        detail = self._required("Duplicidade", reason)
        self._writer.create_relation(issue_id, original_issue_id)
        return self._workflow.transition(issue_id, user, "mark_duplicate", detail).issue

    def _transition(
        self,
        issue_id: int,
        user: CurrentUser,
        action: str,
        label: str,
        reason: str,
    ) -> Issue:
        return self._workflow.transition(
            issue_id,
            user,
            action,
            self._required(label, reason),
        ).issue

    @staticmethod
    def _required(label: str, value: str) -> str:
        if not value or not value.strip():
            raise ValueError(f"{label}: informe uma justificativa objetiva.")
        return f"Operação governada — {label}: {value.strip()}"
