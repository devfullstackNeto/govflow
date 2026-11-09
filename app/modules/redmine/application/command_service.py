"""Comandos confirmados pelo Redmine, sem base local concorrente."""

from app.modules.identity import AuthorizationService, CurrentUser
from app.modules.redmine.application.models import Issue
from app.modules.redmine.application.read_service import (
    RedmineReadService,
    confirm_updated_issue,
    require_issue_version,
)
from app.modules.redmine.application.workflow_service import (
    RedmineWorkflowService,
    TransitionResult,
)
from app.modules.redmine.infrastructure.operational_diagnostics import operational_diagnostics
from app.modules.redmine.providers.issue_writer import IssueWriter


class RedmineCommandService:
    """Fachada de comandos: autoriza, escreve e relê o estado confirmado."""

    _FIELDS_BY_ACTION = {
        "update_own_demand_when_allowed": {"subject", "description", "custom_fields"},
        "assign": {"assigned_to_id"},
        "prioritize": {"priority_id"},
        "classify": {"tracker_id", "custom_fields"},
        "comment": {"notes"},
    }

    def __init__(
        self, writer: IssueWriter, reader: RedmineReadService, expected_issue: Issue | None = None,
    ) -> None:
        self.writer = writer
        self.reader = reader
        self.expected_issue = expected_issue

    def update(
        self, issue_id: int, user: CurrentUser, action: str, changes: dict[str, object]
    ) -> Issue:
        issue_before = self.reader.issue(issue_id)
        require_issue_version(issue_before, self.expected_issue)
        if not AuthorizationService().can(user, action, issue_before):
            raise PermissionError(f"{user.role} não possui permissão para {action}.")
        allowed_fields = self._FIELDS_BY_ACTION.get(action)
        if allowed_fields is None:
            raise ValueError("A ação não permite alteração direta de atributos.")
        if not changes or not set(changes).issubset(allowed_fields):
            raise ValueError("A ação contém atributos que não são permitidos.")
        self.writer.update(issue_id, changes)
        issue = confirm_updated_issue(self.reader, issue_id)
        operational_diagnostics.record_write(issue_id, user.name, action)
        operational_diagnostics.record_read(issue_id)
        return issue

    def comment(self, issue_id: int, user: CurrentUser, notes: str) -> Issue:
        if not notes.strip():
            raise ValueError("O comentário é obrigatório.")
        return self.update(issue_id, user, "comment", {"notes": notes.strip()})

    def transition(
        self,
        issue_id: int,
        user: CurrentUser,
        action: str,
        notes: str | None = None,
        *,
        record_changes: dict[str, object] | None = None,
    ) -> TransitionResult:
        return RedmineWorkflowService(
            self.writer, self.reader, expected_issue=self.expected_issue,
        ).transition(
            issue_id,
            user,
            action,
            notes,
            record_changes=record_changes,
        )
